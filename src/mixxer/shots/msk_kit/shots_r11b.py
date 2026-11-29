"""
shots_r11b.py - round 11, the long shots: 270 and 360 frames.

The batches you asked for at 270 frames (A39 punch loops, A44 dolly zooms with high motion, A49 barrel rolls further
out, A51 flashlight shots, A52 strobe shots) and the new long shots that mix what has worked so far: drone flights,
light reveals and chases, Inverse S whips and cuts, snaps, dolly zooms, push-pasts and barrel rolls (A55-A78).
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from .shotlab import K, LOG, LERP
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r8 as R8
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11 as R11

ROUND = 11
SHOTS = {}
TWO_PI = 2.0 * math.pi
sstep = R9.sstep
BANK, FPV_NAMES, LEAN = R9.BANK, R9.FPV_NAMES, R11.LEAN
A_ = R10.A_
WARM = R11.WARM


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='new', frames=270, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# =============================================================================== helpers for long shots
def speed_timing(path, rel_speed, samples=2000):
    """Loop time (0..1) -> path fraction for a closed path flown at a relative speed rel_speed(fraction) (periodic)."""
    S = [i / samples for i in range(samples + 1)]
    t = [0.0]
    for i in range(samples):
        v = 0.5 * (rel_speed(S[i]) + rel_speed(S[i + 1]))
        t.append(t[-1] + (1.0 / samples) / max(v, 1e-3))
    T = t[-1]
    t = [x / T for x in t]

    def s_of(tt):
        tt %= 1.0
        lo, hi = 0, samples
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if t[mid] <= tt:
                lo = mid
            else:
                hi = mid
        w = (tt - t[lo]) / max(t[hi] - t[lo], 1e-12)
        return (lo + w) / samples
    return s_of


def bump(x, c, w):
    """Smooth periodic bump on 0..1 centred at c with half-width w (1 at the centre, 0 beyond w)."""
    d = abs(((x - c) + 0.5) % 1.0 - 0.5)
    if d >= w:
        return 0.0
    u = 1.0 - d / w
    return u * u * (3 - 2 * u)


def roll_keys_fn(rolls, n, base=0.0):
    """Roll (deg) as a function of loop time t for full barrel rolls: rolls = [(t0, t1, turns)], eased in and out."""
    def fn(t):
        v = base
        for t0, t1, turns in rolls:
            if t >= t1:
                v += 360.0 * turns
            elif t > t0:
                v += 360.0 * turns * sstep(t0, t1, t)
        return v
    return fn


def flash_times(f0, f1, n_flash, accel=True, ratio=0.78):
    """n_flash frames between f0 and f1, gaps shrinking (accel) or growing (not accel) geometrically."""
    if n_flash < 2:
        return [f0]
    r = ratio
    gaps = [r ** k for k in range(n_flash - 1)]
    if not accel:
        gaps = gaps[::-1]
    tot = sum(gaps)
    out, f = [f0], float(f0)
    for g in gaps:
        f += (f1 - f0) * g / tot
        out.append(f)
    res = []
    for v in out:
        v = int(round(v))
        while res and v <= res[-1]:
            v = res[-1] + 1
        res.append(v)
    return res


def strobe_rig(M, f_in0, f_lock, f_unlock, f_out1, n_in=12, n_out=8, energy=700.0, top=True, rad=4.5, far=2.2, extra=(), gaps=(), sync_in=False, ratio_in=0.78):
    """A52's strobes: four 2 m disks either side and a panel overhead, black until f_in0, single-frame flashes alternating
    sides and speeding up to the lock at f_lock, solid until f_unlock, flashes slowing down to f_out1, then black.
    extra: frames that get a single extra flash on every light (e.g. a cut). sync_in: every flash in fires both sides
    (for a low pass on one side, where the far side's flashes are hidden behind the machine). ratio_in: how fast the gaps
    shrink (0.78 snaps in late; 0.9 keeps the early flashes coming every ten frames or so)."""
    lights = []
    for nm, side, x in (('L_StrobeL1', 'L', far), ('L_StrobeL2', 'L', -far), ('L_StrobeR1', 'R', far), ('L_StrobeR2', 'R', -far)):
        y = rad if side == 'L' else -rad
        lights.append((side, SL.area_light(nm, M.to_world((x, y, 3.0)), M.to_world((x * 0.4, 0, 1.0)), 0.0, 2.0, shape='DISK')))
    fin = flash_times(f_in0, f_lock - 1, n_in, accel=True, ratio=ratio_in)
    fout = flash_times(f_unlock + 2, f_out1, n_out, accel=False)
    for side, L in lights:
        mine_in = list(fin) if sync_in else (fin[0::2] if side == 'L' else fin[1::2])
        mine_out = fout[0::2] if side == 'L' else fout[1::2]
        seq = {1: 0.0}
        for f in sorted(set(mine_in + mine_out + [e for e in extra if not (f_lock <= e <= f_unlock + 1)])):
            seq[f] = 1.0
            if (f + 1) not in seq:
                seq[f + 1] = 0.0
        for f in list(seq):
            if f_lock <= f <= f_unlock + 1:
                del seq[f]
        seq[f_lock] = 1.0
        seq[f_unlock + (0 if side == 'L' else 1)] = 0.0
        for g0, g1, fl in gaps:                       # a dark stretch inside the solid part, with its own flashes
            seq[g0 + (0 if side == 'L' else 1)] = 0.0
            for j, f in enumerate(fl):
                if (j % 2 == 0) == (side == 'L'):
                    seq[f], seq[f + 1] = 1.0, 0.0
            seq[g1] = 1.0
        SL.anim(L.data, 'energy', 0, [K(f, energy * seq[f], interp='CONSTANT') for f in sorted(seq)], deg=False)
    if top:
        tl = SL.area_light('L_StrobeTop', M.to_world((0, 0, M.height + 5.0)), M.to_world((0, 0, 0)), 0.0, 1.4 * max(M.length, 3.5), shape='RECTANGLE')
        ks = {1: 0.0, f_lock + 2: 1.0, f_lock + 3: 0.3, f_lock + 4: 1.0, f_unlock - 1: 0.0}
        for k, f in enumerate(fout[::2][:3]):
            ks[f], ks[f + 1] = 0.6 - 0.15 * k, 0.0
        SL.anim(tl.data, 'energy', 0, [K(f, 2.0 * energy * ks[f], interp='CONSTANT') for f in sorted(ks)], deg=False)
    return fin, fout


def key_free_frames(r, n, state, cuts=()):
    """Free camera keyed on every frame from state(f) -> (position, view direction, roll deg, lens), level horizon.
    `cuts` as in R11.key_orbit_frames: the frame before a cut keeps moving to f + 0.5, then holds."""
    Z = Vector((0, 0, 1))
    cutset = set(cuts)
    lk, rk, fk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}, []
    prev = [None, None]

    def pose(f, interp):
        pos, d, roll, lens = state(f)
        d = Vector(d).normalized()
        up0 = Z - d * Z.dot(d)
        if up0.length < 0.25 and prev[0] is not None:
            up0 = prev[0] - d * prev[0].dot(d)
        up0.normalize()
        right0 = d.cross(up0)
        ph = math.radians(roll)
        up = (up0 * math.cos(ph) + right0 * math.sin(ph)).normalized()
        R = Matrix((d.cross(up).normalized(), up, -d)).transposed()
        eul = R.to_euler('XYZ', prev[1]) if prev[1] is not None else R.to_euler('XYZ')
        prev[0], prev[1] = up0, eul
        for k in range(3):
            lk[k].append(K(f, pos[k], interp=interp))
            rk[k].append(K(f, eul[k], interp=interp))
        if lens is not None:
            fk.append(K(f, lens, interp=interp))
    for f in range(0, n + 2):
        pose(f, 'LINEAR')
        if (f + 1) in cutset and 1 <= f <= n:
            pose(f + 0.5, 'CONSTANT')
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)
    if fk:
        SL.anim(r.cam.data, 'lens', 0, fk, deg=False)


def pass_lights(M, specs, az_by_frame, n, energy=650.0, flick=True, ends=()):
    """A18d: lights that come on (with a flicker) the first time the camera passes their azimuth. specs: list of
    (name, make(name) -> light, azimuth). ends: [(frame, multiplier)] applied to all after they are on."""
    ons = []
    for name, make, az in specs:
        hits = R11.crossings(az_by_frame, n, az)
        f_on = int(math.ceil(hits[0])) if hits else 2
        L = make(name)
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, energy, interp='CONSTANT')]
        if flick:
            ks += [K(f_on + 1, energy * 0.12, interp='CONSTANT'), K(f_on + 2, energy * 0.8, interp='CONSTANT'),
                   K(f_on + 3, energy * 0.2, interp='CONSTANT'), K(f_on + 4, energy, interp='CONSTANT')]
        ks += [K(f, energy * m, interp='CONSTANT') for f, m in ends if f > f_on + 4]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
        ons.append(f_on)
    return ons


def unwrap(az):
    keys = sorted(az)
    out = {keys[0]: az[keys[0]]}
    for a, b in zip(keys, keys[1:]):
        v = az[b]
        while v - out[a] > 180:
            v -= 360
        while v - out[a] < -180:
            v += 360
        out[b] = v
    return out


def az_of(r, n):
    az = {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(1, n + 1)}
    az[0], az[n + 1] = az[n], az[1]
    return unwrap(az)


def dark():
    R6.dark_world()
    R6.stage_off()


# =============================================================================== A39: the punch snap loop at 270 frames
@shot('A39-9', 'Punch Loop, Nine Snaps', 'SCL1000', 'A39', 'A39-3\'s snap-and-punch as a 270-frame loop: nine 40 deg snaps round the loader, every one landing on a lens punch.', batch='A39L')
def A39_9(M):
    r, snaps, step = R11.punch_loop(M, 270, 9, 1, -40.0, 5.4, 1.0, (0.1, 0.0, 0.6), 20.0, 30.0)
    return dict(what='The snap orbit with a zoom punch you liked, as a long loop: nine snaps of about 40 deg take it once round the loader, each one landing with the lens slamming in from 20 to 30 mm and easing back out through the hold, like a camera operator zooming in on every new angle. After nine it is back on frame 1.',
                recipe=[f'Nine snaps of {step:.1f} deg every 30 frames, drift 0.2 deg/frame between; keyed to f271 = f1 + 360',
                        'Lens 20 -> 30 mm over 7 frames on each snap, back to 20 over the next 21', '5.4 m out, 1 m up; 10 deg lean on each snap; 270 frames'],
                _names=BANK)


@shot('A39-10', 'Punch Loop, Up and Down', 'KX033', 'A39', 'Six 60 deg snaps round the excavator with a punch on each, stepping between 1 m and 2.4 m.', batch='A39L')
def A39_10(M):
    r, snaps, step = R11.punch_loop(M, 270, 6, 1, 30.0, 8.6, 1.0, (0.0, 0.0, 1.1), 22.0, 34.0, h_steps=[1.0, 2.4, 1.0, 2.4, 1.0, 2.4, 1.0])
    return dict(what='Six bigger snaps round the excavator, each landing on a punch from 22 to 34 mm, and every snap also lifts or drops the camera between 1 m and 2.4 m, so the holds alternate low and high.',
                recipe=[f'Six snaps of {step:.1f} deg every 45 frames; keyed to f271 = f1 + 360', 'Lens 22 -> 34 mm on each snap; height 1.0 / 2.4 m alternating', '8.6 m out; 270 frames'],
                _names=BANK)


@shot('A39-11', 'Punch Loop, Low', 'JLG450AJ', 'A39', 'Eight snaps round the lift from 70 cm off the floor, each with a punch from 18 to 30 mm.', batch='A39L')
def A39_11(M):
    r, snaps, step = R11.punch_loop(M, 270, 8, 1, 15.0, 9.0, 0.7, (0.4, 0.0, 1.1), 18.0, 30.0)
    return dict(what='The punch loop low down on the lift: eight snaps of 45 deg from 70 cm off the floor, the lens punching from 18 to 30 mm as each lands, so the lift looms up and settles on every new angle.',
                recipe=[f'Eight snaps of {step:.1f} deg every 33-34 frames; keyed to f271 = f1 + 360', 'Lens 18 -> 30 mm on each snap', '9 m out, 0.7 m up; 270 frames'],
                _names=BANK)


@shot('A39-12', 'Punch Loop, Two Turns', 'KX033', 'A39', 'Nine 80 deg snaps make two full turns, alternating close and wide, a punch on each.', batch='A39L')
def A39_12(M):
    r, snaps, step = R11.punch_loop(M, 270, 9, 2, 0.0, 8.6, 1.3, (0.0, 0.0, 1.1), 20.0, 30.0, dist_steps=[8.6, 7.2] * 4 + [8.6, 8.6])
    return dict(what='A faster punch loop: nine 80 deg snaps that go twice round the excavator, alternately pushing in to 7.2 m and pulling back to 8.6 m, each with a punch from 20 to 30 mm.',
                recipe=[f'Nine snaps of {step:.1f} deg every 30 frames; two turns, keyed to f271 = f1 + 720', 'Lens 20 -> 30 mm on each snap; distance 8.6 / 7.2 m alternating', '1.3 m up; 270 frames'],
                _names=BANK)


# =============================================================================== A44: dolly zooms with serious motion, 270 frames
def dz_orbit(M, n, target, pivot, az_fn, dist_fn, h_fn, lens_at, lean_fn=lambda p: 0.0):
    """Orbit rig keyed per frame; the lens follows the true distance to `target` so it holds its size (dolly zoom)."""
    r = SL.orbit_rig(M, az=az_fn(0.0), dist=dist_fn(0.0), height=h_fn(0.0), target=target, lens=20, pivot=pivot, shake=True)
    T = Vector(target)
    piv = Vector((pivot[0], pivot[1], 0.0))
    D = []
    for f in range(0, n + 2):
        p = (f - 1) / n
        a = math.radians(az_fn(p))
        c = piv + Vector((dist_fn(p) * math.cos(a), dist_fn(p) * math.sin(a), h_fn(p)))
        D.append((c - T).length)
    d0 = min(D)
    l0, = [lens_at]

    def state(f):
        p = (f - 1) / n
        a = math.radians(az_fn(p))
        c = piv + Vector((dist_fn(p) * math.cos(a), dist_fn(p) * math.sin(a), h_fn(p)))
        return dict(az=az_fn(p), dist=dist_fn(p), h=h_fn(p), lean=lean_fn(p), lens=l0 * (c - T).length / d0)
    R11.key_orbit_frames(r, n, state)
    return r, d0, l0 * max(D) / d0


@shot('A44-4', 'Dolly Zoom Loop, Two Laps', 'SCL1000', 'A44', 'Two laps round the loader while the dolly zoom breathes four times: in close on 16 mm, out wide on 50 mm, the cab holding its size.', batch='A44L')
def A44_4(M):
    cab = (-0.415, 0.0, 0.95)
    k = lambda p: 0.5 - 0.5 * math.cos(TWO_PI * 4 * p)
    r, d0, l1 = dz_orbit(M, 270, cab, (0.0, 0.0), lambda p: -30.0 + 720.0 * p, lambda p: 2.7 * (8.6 / 2.7) ** k(p), lambda p: 1.2 + 1.2 * k(p),
                         16.0, lean_fn=lambda p: -8.0 * math.sin(TWO_PI * 4 * p))
    return dict(what='The cab dolly zoom you liked, turned into a fast loop: the camera laps the loader twice, and four times on the way round it pulls out from 2.7 m to 8.6 m and swoops back in, the lens zooming to hold the cab exactly the same size, so the floor and the dark around it stretch and slam back while the loader turns underneath.',
                recipe=['Orbit -30 -> 690 deg (two laps) Linear to f271 = f1', 'Distance 2.7 <-> 8.6 m (ratio space) and height 1.2 <-> 2.4 m, four cycles',
                        f'Lens follows the true distance to the cab: 16 -> {l1:.0f} mm; 8 deg lean on the way in; 270 frames, loops'],
                _names=LEAN)


@shot('A44-5', 'Dolly Zoom Swing, Platform', 'JLG450AJ', 'A44', 'The platform dolly zoom swinging 100 deg either side of the front and breathing in and out twice; loops.', batch='A44L')
def A44_5(M):
    pl = (2.732, 0.0, 1.0)
    r, d0, l1 = dz_orbit(M, 270, pl, (2.732, 0.0), lambda p: 100.0 * math.sin(TWO_PI * p), lambda p: 2.3 * (9.0 / 2.3) ** (0.5 - 0.5 * math.cos(TWO_PI * 2 * p)),
                         lambda p: 1.5 + 2.4 * (0.5 - 0.5 * math.cos(TWO_PI * p)), 14.0, lean_fn=lambda p: 10.0 * math.cos(TWO_PI * p))
    return dict(what='A44-3 with movement: the camera swings from one side of the platform round the front to the other and back, pulling out from 2.3 m to 9 m and back twice and craning up to 3.9 m, the lens holding the platform the same size, so the boom, the counterweight and the floor slide and stretch behind it.',
                recipe=['Orbit about the platform swinging +/-100 deg on a sine, so it loops', 'Distance 2.3 <-> 9 m twice; height 1.5 -> 3.9 -> 1.5 m',
                        f'Lens follows the distance to the platform: 14 -> {l1:.0f} mm; 270 frames'],
                _names=LEAN)


@shot('A44-6', 'Dolly Zoom Whips', 'SCL1000', 'A44', 'Three vertigo whips: it rips back from 2.6 m to 11 m in under a second while zooming in, then creeps back in, orbiting a third of a turn each time; loops.', batch='A44L')
def A44_6(M):
    cab = (-0.3, 0.0, 0.9)

    def k(p):
        t = (p * 3.0) % 1.0
        return sstep(0.0, 0.24, t) if t < 0.24 else 1.0 - sstep(0.24, 1.0, t)

    def az(p):
        t = (p * 3.0) % 1.0
        c = math.floor(p * 3.0 + 1e-9)
        return 10.0 + 120.0 * (c + t + 0.55 * math.sin(TWO_PI * t) / TWO_PI)
    r, d0, l1 = dz_orbit(M, 270, cab, (0.0, 0.0), az, lambda p: 2.6 * (11.0 / 2.6) ** k(p), lambda p: 1.0 + 1.6 * k(p), 16.0)
    return dict(what='The dolly zoom as a whip: three times round the loader the camera rips back from 2.6 m to 11 m in about 20 frames while the lens slams from 16 to over 60 mm, so the cab stays put and the world behind it collapses toward it, then it creeps back in over the next three seconds, swinging a third of a turn each cycle.',
                recipe=['Three 90-frame cycles: out fast over 22 frames, back in over 68 (smoothstep both ways, no stops)', 'Orbit 120 deg per cycle, fastest during the whip; 360 deg in all, so it loops',
                        f'Lens follows the distance to the cab: 16 -> {l1:.0f} mm; 270 frames'],
                _names=LEAN)


@shot('A44-7', 'Dolly Zoom Drone Loop', 'KX033', 'A44', 'A drone lap that swings close past the cab and far out in front, the lens holding the cab the same size the whole way; loops.', batch='A44L')
def A44_7(M):
    cab = Vector((-1.382, 0.085, 1.857))
    pts = [(-5.0, 2.6, 1.9), (-5.8, -1.0, 2.1), (-3.6, -4.2, 2.4), (0.8, -6.6, 2.9), (6.0, -8.0, 3.4), (11.0, -4.0, 3.9),
           (12.0, 2.0, 3.8), (8.0, 6.8, 3.2), (2.4, 6.6, 2.5), (-2.0, 4.8, 2.0)]
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: tuple(cab), lens=16, bank_k=0.45, max_bank=24.0, corner=0.5)
    D = {f: (r.pos_at[f] - cab).length for f in range(1, 271)}
    d0 = min(D.values())
    lk = [K(f, 16.0 * D[f] / d0, interp='LINEAR') for f in range(1, 271)]
    lk = [K(0, 16.0 * D[270] / d0, interp='LINEAR')] + lk + [K(271, 16.0 * D[1] / d0, interp='LINEAR')]
    SL.anim(r.cam.data, 'lens', 0, lk, deg=False)
    return dict(what='A dolly zoom flown as a drone: one lap round the excavator that swings in close past the back of the cab and sweeps far out in front, the lens zooming the whole way so the cab never changes size, while everything behind it stretches out on the close side and stacks up flat on the far side. It loops.',
                recipe=[f'Closed path {r.path_length:.0f} m, {d0:.1f}-{max(D.values()):.1f} m from the cab; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, natural bank',
                        f'Lens = 16 mm x distance / {d0:.1f} m: 16 -> {16.0 * max(D.values()) / d0:.0f} mm', '270 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== A49: barrel rolls, further out, 270 frames
def roll_orbit(M, n, target, az_fn, dist_fn, h_fn, rolls, lens=20, base=-10.0):
    r = SL.orbit_rig(M, az=az_fn(0.0), dist=dist_fn(0.0), height=h_fn(0.0), target=target, lens=lens, shake=True)
    rf = roll_keys_fn(rolls, n, base)
    R11.key_orbit_frames(r, n, lambda f: dict(az=az_fn((f - 1) / n), dist=dist_fn((f - 1) / n), h=h_fn((f - 1) / n), lean=rf((f - 1) / n)))
    return r


@shot('A49-1', 'Barrel Roll Loop, Spiral Out', 'SCL1000', 'A49', 'Three laps that spiral out to 15 m and back in, a full barrel roll on every lap; loops.', batch='A49L')
def A49_1(M):
    k = lambda p: 0.5 - 0.5 * math.cos(TWO_PI * p)
    roll_orbit(M, 270, (0.1, 0.0, 0.6), lambda p: -20.0 + 1080.0 * p, lambda p: 4.2 * (15.0 / 4.2) ** k(p), lambda p: 1.2 + 4.2 * k(p) + 0.5 * math.sin(TWO_PI * 3 * p),
               [(0.10, 0.24, 1), (0.43, 0.57, 1), (0.76, 0.90, 1)])
    return dict(what='A49 taken further out into the scene: three laps that start close round the loader, spiral out to 15 m and up to 5 m by the middle, then spiral back in, with a full barrel roll on every lap, so the loader goes from filling the frame to a small shape in the dark and back.',
                recipe=['Orbit -20 -> 1060 deg (three laps) Linear to f271 = f1', 'Distance 4.2 -> 15 -> 4.2 m (ratio space) and height 1.2 -> 5.4 -> 1.2 m on one cosine, a small weave',
                        'Three full rolls, each over 38 frames; 10 deg lean between; 20 mm, 270 frames'],
                _names=LEAN)


@shot('A49-2', 'Barrel Roll Loop, Far Lap', 'KX033', 'A49', 'A drone lap that runs far out into the dark and back, two barrel rolls on the far legs; loops.', batch='A49L')
def A49_2(M):
    pts = [(-6.0, 3.2, 1.2), (0.0, 4.4, 1.0), (6.0, 3.6, 1.4), (12.0, 6.0, 2.6), (20.0, 4.0, 4.0), (24.0, -4.0, 5.0), (18.0, -10.0, 4.2),
           (8.0, -9.0, 2.6), (0.0, -5.4, 1.6), (-6.4, -4.2, 1.4), (-9.0, 0.0, 1.4)]
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: (0.0, 0.0, 1.1), lens=20, bank_k=0.45, max_bank=26.0, corner=0.4,
                      roll_fn=roll_keys_fn([(0.30, 0.42, 1), (0.56, 0.68, 1)], 270, 0.0))
    return dict(what='A barrel-roll drone lap that leaves the excavator behind: a fast close pass down one side, then it runs far out into the dark, 24 m away and 5 m up, rolling all the way over twice on the far legs with the excavator small in the frame, and swings back in for the next pass. It loops.',
                recipe=[f'Closed path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; natural bank', 'Two full rolls on the far legs, each over about 32 frames', '20 mm, 270 frames'],
                _names=FPV_NAMES)


@shot('A49-3', 'Barrel Roll Loop, Off-Centre', 'JLG450AJ', 'A49', 'Two laps on an off-centre circle: 6 m from the lift on one side, 17 m on the other, rolling on the far side; loops.', batch='A49L')
def A49_3(M):
    far = lambda p: 0.5 - 0.5 * math.cos(math.radians(20.0 + 720.0 * p))
    roll_orbit(M, 270, (0.4, 0.0, 1.0), lambda p: 20.0 + 720.0 * p, lambda p: 6.0 * (17.0 / 6.0) ** far(p), lambda p: 1.4 + 3.6 * far(p),
               [(0.17, 0.33, 1), (0.67, 0.83, 1)])
    return dict(what='Two laps round the lift on a circle that is pulled off-centre: it skims past the platform end 6 m out and low, then swings far out to 17 m and up to 5 m behind the counterweight, doing a full barrel roll out there on each lap.',
                recipe=['Orbit 20 -> 740 deg Linear to f271 = f1', 'Distance 6 <-> 17 m and height 1.4 <-> 5 m with the orbit angle (near in front, far behind)', 'A full roll on each far side; 20 mm, 270 frames'],
                _names=LEAN)


@shot('A49-4', 'Barrel Roll Loop, High and Swoop', 'SCL1000', 'A49', 'Three high, wide laps at 10-18 m, swooping down close to the loader once a lap, rolling on each climb out; loops.', batch='A49L')
def A49_4(M):
    sw = lambda p: (0.5 + 0.5 * math.cos(TWO_PI * 3 * p)) ** 3
    roll_orbit(M, 270, (0.1, 0.0, 0.6), lambda p: 0.0 + 1080.0 * p, lambda p: 16.0 * (3.6 / 16.0) ** sw(p), lambda p: 8.0 - 7.0 * sw(p),
               [(0.06, 0.2, 1), (0.39, 0.53, 1), (0.72, 0.86, 1)], lens=22)
    return dict(what='High and far: three laps round the loader 16 m out and 8 m up, looking down on it small in the dark, and once a lap the drone swoops down to 3.6 m and 1 m off the floor, rolls over as it climbs back out, and carries on.',
                recipe=['Orbit 0 -> 1080 deg Linear to f271 = f1', 'Distance 16 -> 3.6 m and height 8 -> 1 m in a sharp swoop once per lap', 'A full roll on each climb out; 22 mm, 270 frames'],
                _names=LEAN)


# =============================================================================== A51: flashlight drone, 270 frames
def torch_loop(M, pts, aim, lens=20, bank_k=0.45, max_bank=26.0, corner=0.5, laps=1, roll_fn=None, dir_sigma=1.5):
    dark()
    r = R11.fpv_loop2(M, pts, 270, aim, lens=lens, bank_k=bank_k, max_bank=max_bank, corner=corner, laps=laps, roll_fn=roll_fn, dir_sigma=dir_sigma)
    R11.flashlight(r.cam)
    return r


def look_ahead_aim(target, *unused, sigma=11.0, **kw):
    """Aim at the machine with a steady view (R11.over_aim): over the machine the camera yaws round smoothly instead of
    flipping, and never looks straight down."""
    return R11.over_aim(target, sigma=sigma)


TORCH = 'Torch on the camera: soft-edged 64 deg beam, a dim 120 deg spill and a faint bounce, nothing else lit'


@shot('A51-2', 'Torch Lap, Three Levels', 'KX033', 'A51', 'Three laps round the excavator in a dark room lit only by the drone\'s torch: low, then higher, then high, and back down.', batch='A51a')
def A51_2(M):
    pts = []
    hs = [0.9, 1.0, 1.2, 1.5, 1.9, 2.2, 2.4, 2.6, 2.9, 3.3, 3.7, 3.9, 3.9, 3.6, 3.0, 2.2, 1.5, 1.0]
    for k, h in enumerate(hs):
        a = TWO_PI * k / 6.0
        rad = 6.4 + 0.6 * math.cos(2 * a)
        pts.append((rad * math.cos(a), rad * 0.85 * math.sin(a), h))
    r = torch_loop(M, pts, lambda fr, pos, tan: (0.0, 0.0, 1.1), corner=0.3)
    return dict(what='Your Headlight Lap at 270 frames with the softer torch: three laps round the excavator, the first low at 0.9 m, the second at head height, the third up at 3.9 m looking down into the cab, then dropping back down into the first. Only the torch lights it, so the excavator appears wherever the drone looks.',
                recipe=[f'Closed path winding three times, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, natural bank', TORCH, '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A51-3', 'Torch Figure Eight', 'SCL1000', 'A51', 'A torch-lit figure eight round both ends of the loader, crossing over the middle.', batch='A51a')
def A51_3(M):
    pts = []
    for k in range(20):
        t = TWO_PI * k / 20.0
        pts.append((5.4 * math.sin(t), 2.9 * math.sin(2 * t), 1.0 + 2.2 * (0.5 + 0.5 * math.cos(2 * t))))
    r = torch_loop(M, pts, look_ahead_aim((0.1, 0.0, 0.6), 1.6, 3.2), corner=0.5, dir_sigma=2.5)
    # over the middle the torch is under 2 m from the loader's roof: dim it with distance so it never burns out
    C = Vector((0.1, 0.0, 0.6))
    for name, e in (('L_Torch', 2400.0), ('L_TorchSpill', 2400.0 * 0.12)):
        ob = bpy.data.objects[name]
        ks = [K(f, e * max(0.3, min(1.0, ((r.pos_at[(f - 1) % 270 + 1] - C).length / 4.5) ** 2)), interp='LINEAR') for f in range(1, 272)]
        SL.anim(ob.data, 'energy', 0, ks, deg=False)
    return dict(what='A figure eight in the dark: the drone loops round the bucket end, crosses over the middle of the loader at 3.2 m, loops round the back and crosses again, its torch raking over the loader from every side. Over the middle the camera yaws smoothly round rather than looking straight down.',
                recipe=[f'Closed figure-eight path, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', TORCH, '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A51-4', 'Torch Lap, Hop', 'JLG450AJ', 'A51', 'An oval round the lift by torchlight, low down the sides, hopping up over the platform and the counterweight at each end.', batch='A51a')
def A51_4(M):
    pts = []
    for k in range(16):
        a = TWO_PI * k / 16.0
        x, y = 8.2 * math.cos(a), 4.6 * math.sin(a)
        pts.append((x, y, 1.0 + 2.8 * abs(math.cos(a)) ** 3))
    r = torch_loop(M, pts, lambda fr, pos, tan: (0.4, 0.0, 1.0), corner=0.4, laps=2)
    return dict(what='Two torch-lit laps of an oval round the lift: low and fast down each side with the beam sweeping along the wheels and boom, then hopping up to almost 4 m over each end, looking down on the platform and the counterweight.',
                recipe=[f'Closed oval {r.path_length:.0f} m per lap, flown twice; height 1.0 m at the sides, 3.8 m at the ends', TORCH, '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A51-5', 'Torch Spiral', 'KX033', 'A51', 'Two laps spiralling up from 0.8 m to 5 m round the excavator by torchlight, then a long dive back down.', batch='A51a')
def A51_5(M):
    pts = []
    for k in range(15):
        a = TWO_PI * k / 8.0
        pts.append((6.6 * math.cos(a), 5.6 * math.sin(a), 0.8 + 4.2 * k / 14.0))
    pts += [(5.4, -4.6, 4.2), (7.2, -2.2, 2.4)]
    r = torch_loop(M, pts, lambda fr, pos, tan: (0.0, 0.0, 1.2), corner=0.4)
    return dict(what='A spiral by torchlight: two laps that climb steadily from 0.8 m to 5 m, the beam moving up the excavator from the tracks to the cab roof, then the drone dives back down in a long sweep to the start.',
                recipe=[f'Closed path {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', TORCH, '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A51-6', 'Torch Snaps', 'SCL1000', 'A51', 'Snap orbit in the dark: nine snaps round the loader, the torch beam swinging across it on every snap.', batch='A51b')
def A51_6(M):
    dark()
    r, snaps, step = R11.punch_loop(M, 270, 9, 1, -30.0, 4.8, 1.0, (0.1, 0.0, 0.6), 20.0, 26.0)
    R11.flashlight(r.cam)
    return dict(what='The snap orbit in a pitch-dark room with the torch on the camera: nine snaps of 40 deg round the loader, and on every snap the beam whips across it and lands on a new face, with a small zoom punch, then drifts while the shadows settle.',
                recipe=[f'Nine snaps of {step:.1f} deg every 30 frames, drift between; keyed to f271 = f1 + 360', 'Lens 20 -> 26 mm punch on each snap', TORCH + '; 270 frames, loops'],
                _names=BANK)


@shot('A51-7', 'Torch Search', 'KX033', 'A51', 'Circling the excavator in the dark while the torch searches it: bucket, cab, tracks, boom, round and round.', batch='A51b')
def A51_7(M):
    dark()
    r = SL.orbit_rig(M, az=30, dist=6.4, height=1.6, target=(0, 0, 1.0), lens=22, shake=True)
    pts = [Vector(v) for v in [(1.6, -0.2, 0.3), (-1.3, 0.1, 2.0), (-0.9, 0.4, 0.4), (1.1, -0.1, 2.1), (0.2, -0.3, 1.0), (-1.9, 0.0, 1.2)]]

    def tgt(p):
        u = p * len(pts)
        return R10.cbspline(pts, u)
    n = 270
    R11.key_orbit_frames(r, n, lambda f: dict(az=30.0 + 360.0 * (f - 1) / n, dist=6.4, h=1.6 + 0.4 * math.sin(TWO_PI * 2 * (f - 1) / n), lean=-6.0))
    for i in range(3):
        SL.anim(r.target, 'location', i, [K(f, tgt((f - 1) / n)[i], interp='LINEAR') for f in range(0, n + 2)], deg=False)
    R11.flashlight(r.cam)
    return dict(what='Someone searching the excavator with a torch: the camera circles it once, slowly, and the beam roams over it the whole time, from the bucket up to the cab, down to the tracks, up the boom and round again, finding each part in the dark.',
                recipe=['Orbit 30 -> 390 deg Linear to f271 = f1, 6.4 m out, 1.2-2.0 m up', 'Aim wanders on a closed curve through the bucket, cab, tracks, boom and counterweight', TORCH + '; 22 mm, 270 frames, loops'],
                _names=LEAN)


@shot('A51-8', 'Torch Barrel Rolls', 'JLG450AJ', 'A51', 'Two torch-lit laps round the lift with a full barrel roll on each, the beam rolling across it.', batch='A51b')
def A51_8(M):
    dark()
    r = roll_orbit(M, 270, (0.4, 0.0, 1.0), lambda p: -20.0 + 720.0 * p, lambda p: 7.6 + 1.0 * math.cos(TWO_PI * 2 * p), lambda p: 1.8 + 1.0 * math.sin(TWO_PI * 2 * p),
                   [(0.12, 0.27, 1), (0.62, 0.77, 1)])
    R11.flashlight(r.cam)
    return dict(what='A49\'s barrel roll in the dark: two laps round the lift, weaving up and down, and on each lap the drone rolls all the way over, so the torch beam and the lift turn over together.',
                recipe=['Orbit -20 -> 700 deg Linear to f271 = f1, 6.6-8.6 m out, 0.8-2.8 m up', 'A full roll on each lap over 40 frames', TORCH + '; 20 mm, 270 frames, loops'],
                _names=LEAN)


@shot('A51-9', 'Torch Crash Zooms', 'KX033', 'A51', 'A slow circle in the dark with six crash zooms onto parts the torch finds: bucket, cab, tracks, boom.', batch='A51b')
def A51_9(M):
    dark()
    n = 270
    r = SL.orbit_rig(M, az=20, dist=7.2, height=1.5, target=(0, 0, 1.0), lens=20, shake=True)
    hits = [(20, (1.6, -0.2, 0.3)), (65, (-1.4, 0.1, 2.0)), (110, (-0.9, 0.5, 0.4)), (155, (1.1, -0.1, 2.1)), (200, (-2.0, 0.0, 1.2)), (245, (0.6, -0.3, 1.0))]
    home = Vector((0.0, 0.0, 1.0))

    def zoom(f):
        z, aim = 0.0, Vector(home)
        for f0, q in hits:
            for s in (-n, 0, n):
                x = f - (f0 + s)
                if -6 <= x <= 30:
                    a = sstep(-6, -1, x) if x < 0 else (1.0 if x < 14 else 1.0 - sstep(14, 30, x))
                    if a > z:
                        z, aim = a, home.lerp(Vector(q), a)
        return z, aim
    R11.key_orbit_frames(r, n, lambda f: dict(az=20.0 + 360.0 * (f - 1) / n, dist=7.2, h=1.5, lean=-5.0, lens=20.0 + 46.0 * zoom(f)[0] ** 1.5))
    for i in range(3):
        SL.anim(r.target, 'location', i, [K(f, zoom(f)[1][i], interp='LINEAR') for f in range(0, n + 2)], deg=False)
    R11.flashlight(r.cam, cone=58.0)
    return dict(what='Crash zooms by torchlight: the camera circles the excavator slowly in the dark, and six times the torch lands on a part and the lens crashes in on it, from 20 to 66 mm in five frames, holds, then eases back out as the circle carries on: bucket, cab, tracks, boom, counterweight, arm.',
                recipe=['Orbit one turn Linear to f271 = f1, 7.2 m out', 'Six crash zooms: aim and lens snap in over 5 frames, hold 14, ease out over 16', TORCH + '; 270 frames, loops'],
                _names=LEAN)


# =============================================================================== A52: strobe shots, 270 frames
STROBE = 'Four 2 m disks either side and a panel overhead, Constant keys: single-frame flashes alternating sides'


def strobe_pass(M, pts, pkeys, aim=None, lens=20, natural=True, n=270, lens_fn=None):
    dark()
    return R11.fpv_open2(M, pts, pkeys, aim or (lambda fr, pos, tan: (0.3, 0.0, 1.0)), n=n, lens=lens, bank_k=0.45, max_bank=24.0, natural=natural,
                         lens_fn=lens_fn)


@shot('A52-1', 'Strobe Pass, High', 'JLG450AJ', 'A52', 'The strobe pass from high up: the drone screams in from 16 m, slows over the lift 6.5 m up looking down, and screams away.', batch='A52a')
def A52_1(M):
    A = A_(270)
    pts = [(-42, 14, 15), (-26, 9, 11), (-12, 5, 8), (-4, 3.2, 6.6), (4, 2.8, 6.4), (12, 0, 7.4), (24, -6, 10), (38, -12, 14)]
    r = strobe_pass(M, pts, [K(1, 0.0, vout=1.25 * A, out=0.3), K(135, 0.5, vel=0.7 * A, inn=0.35, out=0.35), K(270, 1.0, vin=1.25 * A, inn=0.3)], aim=lambda fr, pos, tan: (0.4, 0.0, 1.0))
    fin, fout = strobe_rig(M, 10, 94, 180, 258, n_in=22, n_out=14)
    return dict(what='A52 from up high: out of black the drone dives in from 16 m and far away while the strobes stutter faster and faster, the lights lock on as it slows over the lift 6.5 m up, looking straight down past the boom, then it climbs away and the strobes stutter out to black.',
                recipe=[f'Smooth {r.path_length:.0f} m path; {r.peak_speed:.0f} m/s at the ends, slowest overhead; natural bank', f'{STROBE}: f10-f93 speeding up, solid f94-f180, slowing to f258, black after',
                        '20 mm, 270 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A52-2', 'Strobe Pass, Low and Far', 'KX033', 'A52', 'Skimming the floor at half a metre from 70 m out, strobing in, past the excavator\'s side, and away.', batch='A52a')
def A52_2(M):
    A = A_(270)
    pts = [(-70, 7, 1.4), (-48, 6, 1.0), (-26, 4.6, 0.6), (-10, 3.6, 0.5), (0, 3.2, 0.55), (10, 3.4, 0.6), (26, 0.0, 0.8), (44, -8, 1.0)]
    path, C = R9.SmoothPath(pts), Vector((0.0, 0.0, 0.9))
    zoom = lambda fr: 20.0 + 40.0 * sstep(12.0, 60.0, (path.at(fr) - C).length)      # long lens far out so every flash shows the machine
    r = strobe_pass(M, pts, [K(1, 0.0, vout=1.2 * A, out=0.3), K(150, 0.62, vel=0.75 * A, inn=0.35, out=0.35), K(270, 1.0, vin=1.1 * A, inn=0.3)], aim=lambda fr, pos, tan: (0.0, 0.0, 0.9),
                    lens_fn=zoom)
    fin, fout = strobe_rig(M, 8, 112, 190, 258, n_in=30, n_out=14, sync_in=True, ratio_in=0.9)
    return dict(what='The strobe pass low and from far away: the drone comes in low from 70 m out in the dark on a long lens, dropping to half a metre off the floor, and the strobes show the excavator far off and growing with every flash, the lens widening as it closes, until they lock on as it rushes past the side; then it races away and the flashes fade out.',
                recipe=[f'Smooth {r.path_length:.0f} m path at 0.5-1.4 m up; {r.peak_speed:.0f} m/s at its fastest', 'Four 2 m disks either side and a panel overhead, Constant keys: single-frame flashes on both sides at once f8-f111, every ten frames at first; solid f112-f190; alternating sides out to f258',
                        'Lens 60 mm at 70 m out, widening to 20 mm inside 12 m; 1.4 m up far out, 0.5 m past the machine', '270 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A52-3', 'Strobe Pass, Double', 'SCL1000', 'A52', 'Two passes: down one side, a hairpin behind the loader in a burst of strobes, back up the other side.', batch='A52a')
def A52_3(M):
    A = A_(270)
    pts = [(30, 14, 1.6), (16, 6, 1.0), (6, -3.0, 0.8), (-2, -3.2, 0.8), (-8, -2.4, 1.0), (-10, 0.0, 1.2), (-8, 2.4, 1.0), (-2, 3.2, 0.8),
           (6, 3.0, 0.8), (16, -6, 1.0), (30, -14, 1.6)]
    r = strobe_pass(M, pts, [K(1, 0.0, vout=1.2 * A, out=0.3), K(135, 0.5, vel=0.85 * A, inn=0.35, out=0.35), K(270, 1.0, vin=1.2 * A, inn=0.3)], aim=lambda fr, pos, tan: (0.1, 0.0, 0.6))
    fin, fout = strobe_rig(M, 16, 74, 196, 252, n_in=12, n_out=10, gaps=[(122, 140, [124, 127, 129, 131, 133, 135, 137, 138])])
    return dict(what='The strobe pass twice over: the drone strobes in toward the loader, passes down its right side with the lights on, hairpins round behind it in a burst of flashes, passes back up the left side lit again, and strobes out as it leaves.',
                recipe=[f'Smooth {r.path_length:.0f} m path at 0.8-1.6 m; {r.peak_speed:.0f} m/s at its fastest', f'{STROBE}: in f16-f73, solid f74-f121, a flash burst through the hairpin f122-f139, solid to f196, out to f252',
                        '20 mm, 270 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A52-4', 'Strobe Sky Drop', 'JLG450AJ', 'A52', 'A sky drop from 46 m up, the strobes flickering the lift into view below, lights on for the skim past, strobing out.', batch='A52a')
def A52_4(M):
    A = A_(270)
    pts = [(48, 34, 46), (34, 24, 32), (21, 15.5, 18.5), (11, 8, 7.6), (5.2, 5.0, 2.6), (2.0, 4.4, 1.3), (-1.8, 4.6, 1.2), (-5.6, 3.8, 1.5),
           (-9.5, 1.2, 2.4), (-13, -3, 4), (-14, -10, 6), (-10, -18, 9)]
    r = strobe_pass(M, pts, [K(1, 0.0, vout=1.35 * A, out=0.3), K(140, 0.62, vel=0.85 * A, inn=0.35, out=0.35), K(270, 1.0, vin=0.8 * A, inn=0.35)],
                    aim=lambda fr, pos, tan: (0.3, 0.0, 1.0), natural=False)
    fin, fout = strobe_rig(M, 10, 104, 192, 258, n_in=24, n_out=14)
    return dict(what='The sky drop through strobes: the drone falls from 46 m above in the dark, each strobe showing the lift far below and a little bigger, the lights lock on as it pulls out and skims past, then it climbs away round the back while the strobes stutter out.',
                recipe=[f'Smooth {r.path_length:.0f} m path from 46 m up; {r.peak_speed:.0f} m/s at its fastest, {r.end_speed:.0f} at the end', f'{STROBE}: f10-f103, solid f104-f192, out to f258',
                        '20 mm, 270 frames, loops through black'],
                _names=FPV_NAMES)


def strobe_lights_only(M, rad=4.5, far=2.2):
    out = []
    for nm, side, x in (('L_StrobeL1', 'L', far), ('L_StrobeL2', 'L', -far), ('L_StrobeR1', 'R', far), ('L_StrobeR2', 'R', -far)):
        y = rad if side == 'L' else -rad
        out.append((side, SL.area_light(nm, M.to_world((x, y, 3.0)), M.to_world((x * 0.4, 0, 1.0)), 0.0, 2.0, shape='DISK')))
    return out


@shot('A52-5', 'Strobe Snaps', 'KX033', 'A52', 'A snap orbit in the dark: every snap is a burst of strobes, every hold is lit; six snaps, black at both ends.', batch='A52b')
def A52_5(M):
    dark()
    n = 270
    snaps, drift = [(22, 30), (62, 70), (102, 110), (142, 150), (182, 190), (222, 230)], 0.25
    step = (360.0 - drift * (n - 48)) / 6
    r = SL.orbit_rig(M, az=30, dist=8.4, height=1.3, target=(0, 0, 1.1), lens=24, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(30.0, snaps, step, drift, n + 1))
    SL.anim(r.mover, 'location', 2, R10.stepped([1.3, 2.6, 1.0, 2.8, 1.2, 2.4, 1.3], snaps, n + 1), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, n + 1))
    E = 700.0
    for side, L in strobe_lights_only(M):
        seq = {1: 0.0}
        for k, (s0, s1) in enumerate(snaps):
            fl = [s0 - 6, s0 - 3, s0, s0 + 2, s0 + 4, s0 + 6] if k == 0 else [s0, s0 + 2, s0 + 4, s0 + 6]
            for j, f in enumerate(fl):
                if (j % 2 == 0) == (side == 'L'):
                    seq[f], seq[f + 1] = 1.0, 0.0
                else:
                    seq.setdefault(f, 0.0)
            if k < len(snaps) - 1:
                seq[s1] = 1.0
                seq[snaps[k + 1][0] - 1] = 0.0
            else:
                for f in (s1 + 3, s1 + 9, s1 + 17, s1 + 27):
                    if (f % 2 == 0) == (side == 'L'):
                        seq[f], seq[f + 1] = 1.0, 0.0
        SL.anim(L.data, 'energy', 0, [K(f, E * seq[f], interp='CONSTANT') for f in sorted(seq)], deg=False)
    return dict(what='Strobes and snaps together: the excavator is dark until the first snap, then every snap round it happens in a burst of strobes and every hold that follows is lit, so the image jumps to a new angle in flashes and settles in light. After the sixth snap the strobes stutter out to black, and the snaps add up to one full turn.',
                recipe=[f'Six snaps of {step:.1f} deg every 40 frames, drift between, height stepping 1.0-2.8 m; keyed to f271 = f1 + 360', 'Four disks: four alternating flashes through each snap, solid through each hold, black before the first and after the last',
                        '24 mm, 270 frames, loops through black'],
                _names=BANK)


@shot('A52-6', 'Strobe Chase', 'SCL1000', 'A52', 'Three fast laps round the loader lit only by strobes at first, the lights locking on for the middle lap, then strobing out.', batch='A52b')
def A52_6(M):
    dark()
    r = SL.orbit_rig(M, az=-30, dist=4.2, height=1.1, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = R10.loop_progress(270)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 1050.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.1 + 0.35 * sin(p * 6 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    fin, fout = strobe_rig(M, 8, 96, 182, 256, n_in=20, n_out=16, rad=3.6, far=1.4)
    return dict(what='The chase orbit through strobes: three fast laps round the loader in the dark, lit only by single-frame strobes that come faster and faster until they lock on for the middle lap, then break up and slow down until it is black again.',
                recipe=['Orbit -30 -> 1050 deg (three laps) Linear, 4.2 m out, bobbing; 14 deg lean', f'{STROBE}, 3.6 m out: f8-f95 speeding up, solid f96-f182, out to f256',
                        '18 mm, 270 frames, loops through black'],
                _names=BANK)


@shot('A52-7', 'Strobe Cuts', 'JLG450AJ', 'A52', 'Six whip-through set-ups round the lift; every cut is a strobe flash and every set-up flickers on, holds and flickers off.', mb_pos='START', batch='A52b')
def A52_7(M):
    dark()
    n = 270
    setups = [(1, 45, (175, 80), (14, 14), (10.5, 10.5), (0.0, 1.2), 24, (14, 3)),
              (46, 90, (70, -20), (48, 24), (13.0, 9.0), (1.2, 1.0), 20, (10, 2)),
              (91, 135, (-15, -105), (5, 5), (8.2, 8.2), (0.8, 1.0), 18, (16, 4)),
              (136, 180, (255, 165), (26, 14), (11.0, 9.4), (-1.2, 1.4), 24, (14, 3)),
              (181, 225, (125, 35), (4, 4), (8.6, 8.6), (1.6, 0.8), 18, (18, 4)),
              (226, 270, (335, 245), (36, 20), (12.0, 10.0), (0.0, 1.2), 22, (14, 3))]
    R10.whip_cuts(M, setups, strength=2, lens0=24)
    E = 700.0
    for side, L in strobe_lights_only(M):
        seq = {1: 1.0}
        for f0, f1, *_ in setups:
            on = 1.0
            seq[f0] = on
            seq[f0 + 1] = 0.0
            seq[f0 + (3 if side == 'L' else 4)] = 1.0
            seq[f0 + (4 if side == 'L' else 5)] = 0.0
            seq[f0 + 7] = 1.0
            seq[f1 - 7] = 0.0
            seq[f1 - (4 if side == 'L' else 3)] = 1.0
            seq[f1 - (3 if side == 'L' else 2)] = 0.0
        SL.anim(L.data, 'energy', 0, [K(f, E * seq[f], interp='CONSTANT') for f in sorted(seq)], deg=False)
    return dict(what='The cut loop through strobes: six whip-through set-ups round the lift, and the light is cut with the picture: every cut lands on a strobe flash, the set-up flickers on and holds lit through its slow middle, then flickers off just before it whips out into the next flash.',
                recipe=['Six set-ups of 45 frames on Inverse S 2 (as A38-9, slower)', 'Four disks: flash on each cut frame, flicker on over 7 frames, solid, flicker off over the last 7', 'Shutter Position Start; 270 frames, loops'],
                _names=BANK)


@shot('A52-8', 'Strobe Orbit, High and Far', 'KX033', 'A52', 'Strobing in on an orbit 14 m out and 9 m up, diving in close for the lit lap, climbing back out into the strobes.', batch='A52b')
def A52_8(M):
    dark()
    n = 270
    k = lambda p: (0.5 - 0.5 * math.cos(TWO_PI * p)) ** 1.5
    r = SL.orbit_rig(M, az=0, dist=14.0, height=9.0, target=(0, 0, 1.1), lens=22, shake=True)
    R11.key_orbit_frames(r, n, lambda f: dict(az=450.0 * (f - 1) / n, dist=14.0 * (5.4 / 14.0) ** k((f - 1) / n), h=9.0 - 7.6 * k((f - 1) / n),
                                              lean=-8.0 - 8.0 * k((f - 1) / n)))
    fin, fout = strobe_rig(M, 10, 92, 186, 258, n_in=24, n_out=16)
    return dict(what='The strobes from high and far: the camera circles 14 m out and 9 m up looking down on the excavator as the strobes stutter in, then dives in on the orbit to 5.4 m and 1.4 m off the floor just as the lights lock on, laps it close, and climbs back out into the strobes and black.',
                recipe=['Orbit 0 -> 450 deg; distance 14 -> 5.4 -> 14 m and height 9 -> 1.4 -> 9 m on one curve', f'{STROBE}: in f10-f91, solid f92-f186, out to f258', '22 mm, 270 frames, loops through black'],
                _names=LEAN)


# =============================================================================== new long shots, batch 1: light + flight (270)
def runway_pairs(M, xs_by_frame, n, pairs, ahead=9.0, behind=3.0, y=2.2, first_on=4, energy=170.0):
    def first(cond):
        return next((f for f in range(1, n + 1) if cond(xs_by_frame[f])), n + 1)
    for i, xk in enumerate(pairs):
        f_on = max(first_on, first(lambda x, xk=xk: x >= xk - ahead))
        f_off = first(lambda x, xk=xk: x >= xk + behind)
        for side, yy in (('L', y), ('R', -y)):
            R11.pool(M, f'L_Way{side}{i}', xk, yy, f_on, energy=energy, f_off=f_off)


@shot('A55', 'Runway to Light Chase', 'KX033', None, 'Out of black down a runway of floor lights, straight into a lap round the excavator with the light chase following, then up and away into black.', frames=270, batch='L1')
def A55(M):
    dark()
    R8.runway_stage()
    pts = [(-52, 0.4, 0.9), (-38, 0.3, 0.8), (-24, 0.3, 0.9), (-12, 0.6, 1.1), (-6.4, -2.2, 1.3), (-2.4, -6.0, 1.4), (3.0, -6.2, 1.5),
           (6.6, -2.2, 1.6), (6.6, 2.4, 1.6), (3.0, 6.2, 1.5), (-2.4, 6.4, 1.4), (-6.6, 2.4, 1.4), (-6.6, -2.4, 1.7), (-2.2, -6.6, 2.4),
           (4.0, -9.0, 4.0), (12.0, -10.0, 7.0), (22.0, -8.0, 10.0)]
    A = A_(270)
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=1.0 * A, out=0.3), K(135, 0.52, vel=0.9 * A, inn=0.35, out=0.35), K(270, 1.0, vin=1.2 * A, inn=0.3)],
                      lambda fr, pos, tan: (0.0, 0.0, 1.1), n=270, lens=20, bank_k=0.45, max_bank=26.0)
    xs = {f: r.pos_at[f].x for f in range(0, 272)}
    runway_pairs(M, xs, 270, [-36.0, -30.0, -24.0, -18.0, -12.0])
    az = {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(0, 272)}
    R11.chase_lamps(M, R11.ring(14, 3.6), unwrap(az), 270, E=190.0)
    return dict(what='A54 and A53 in one flight: out of black the drone races down a runway, pairs of floor lights popping on ahead of it and going out behind, then it peels straight into a lap and a quarter round the excavator while a ring of floor lights flares up as it passes each one, a comet chasing it round. Then it climbs away into the dark and the last lights fade.',
                recipe=[f'Smooth {r.path_length:.0f} m path: runway at 0.8-1.1 m, lap 6.4 m out, climb out to 10 m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, natural bank',
                        'Five runway pairs on 9 m ahead, off 3 m behind; fourteen chase lamps on a 3.6 m circle flaring as the drone passes', '20 mm, 270 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A56', 'Torch, Then Lights On', 'SCL1000', None, 'Torchlight only, until the ring of lights comes on one by one as the drone passes; they flicker out and the torch carries on; loops.', frames=270, batch='L1')
def A56(M):
    dark()
    pts = [(5.2 * math.cos(a), 4.6 * math.sin(a), 1.4 + 0.6 * math.sin(2 * a)) for a in [TWO_PI * k / 12.0 for k in range(12)]]
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: (0.1, 0.0, 0.6), lens=20, bank_k=0.45, max_bank=24.0, corner=0.3, laps=2)
    R11.flashlight(r.cam)

    def disk(name, a):
        return lambda nm: SL.area_light(nm, M.to_world((5.6 * math.cos(math.radians(a)), 5.6 * math.sin(math.radians(a)), 2.6)), M.to_world((0, 0, 0.6)), 0.0, 2.0, shape='DISK')
    az = az_of(r, 270)
    out = [(198, 0.25), (199, 1.0), (202, 0.08), (203, 0.85), (204, 0.0), (206, 0.6), (207, 0.0), (208, 0.3), (209, 0.0)]
    first = az[1]
    specs = [(f'L_Orb{i}', disk(f'L_Orb{i}', first + 25 + 55 * i), first + 25 + 55 * i) for i in range(6)]
    ons = pass_lights(M, specs, az, 270, energy=600.0, ends=out)
    return dict(what='Torch and studio lights together: the drone circles the loader twice in a dark room with only its torch, and on the first lap six soft lights come on one by one as it passes each, until the loader is fully lit; on the second lap they all flicker out together and it is back to the torch, which is how the loop starts.',
                recipe=[f'Closed path {r.path_length:.0f} m per lap, flown twice; natural bank', f'Six 2 m disk lights 5.6 m out on as the drone passes ({", ".join("f%d" % f for f in ons)}), all flicker out f198-f209',
                        'Torch on the camera throughout; 20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A57', 'Pillar Snaps', 'JLG450AJ', None, 'Snap orbit round the lift: every snap lands as a floor light shoots up into a pillar beside it, until six are up; they sink back at the end; loops.', frames=270, batch='L1')
def A57(M):
    dark()
    R8.runway_stage()
    n = 270
    snaps, drift = [(16, 24), (56, 64), (96, 104), (136, 144), (176, 184), (216, 224)], 0.25
    step = (360.0 - drift * (n - 48)) / 6
    az0 = 20.0
    r = SL.orbit_rig(M, az=az0, dist=9.4, height=1.4, target=(0.4, 0, 1.0), lens=24, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(az0, snaps, step, drift, n + 1))
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, n + 1))
    a = az0
    fp = 1
    for k, (s0, s1) in enumerate(snaps):
        a += drift * (s0 - fp) + step
        fp = s1
        lam = math.radians(a + 32.0)
        x, y = 5.6 * math.cos(lam), 3.4 * math.sin(lam)
        R11.pool(M, f'L_Base{k}', x, y, 1, energy=150.0)
        R11.light_pillar(M, f'L_Pillar{k}', x, y, s1 - 3, h=3.2, energy=150.0, f_down=246 + 2 * k, fall=6, face=(0.4, 0.0))
    return dict(what='A snap orbit that builds the light: six floor lamps glow round the lift in the dark, and every time the camera snaps to a new angle, the lamp just beside it shoots up into a 3.2 m pillar of light, so the lift gets brighter with every snap. At the end the pillars sink back into the floor one after another, back to the six glowing lamps the loop started with.',
                recipe=[f'Six snaps of {step:.1f} deg every 40 frames, drift between; keyed to f271 = f1 + 360', 'Six floor lamps on an oval round the lift, on throughout; each grows into a pillar as the snap beside it lands; they sink f246-f262',
                        '24 mm, 270 frames, loops'],
                _names=BANK)


@shot('A58', 'Light Chase Rollercoaster', 'SCL1000', None, 'A53\'s light chase on a rollercoaster: three laps cresting high and diving low, a floor ring and a floating ring of lights chasing it.', frames=270, batch='L1')
def A58(M):
    hfn = lambda p: 2.4 + 1.8 * math.cos(TWO_PI * 4 * p)
    r, az = R11.chase_orbit(M, 270, lambda p: 1080.0 * p, lambda p: 5.4 + 1.6 * math.cos(TWO_PI * 4 * p), hfn,
                            lambda p: -12.0 - 9.0 * math.sin(TWO_PI * 4 * p), (0.1, 0.0, 0.6))
    lamps = R11.ring(12, 2.5) + R11.ring(12, 2.3, z=2.6, a0=15.0)
    hi = lambda f: sstep(1.4, 3.4, hfn((f - 1) / 270.0))
    R11.chase_lamps(M, lamps, az, 270, E=180.0, weight=lambda i, f: (1.0 - hi(f)) if i < 12 else 0.35 + 0.65 * hi(f))
    return dict(what='Your new favourite on a rollercoaster: three laps round the loader in the dark, cresting four times at 4.2 m and 7 m out and diving to 0.6 m and 3.8 m in, with the light chase following it round, the floating ring of lights taking over when it is high and the floor ring when it dives.',
                recipe=['Orbit 0 -> 1080 deg Linear to f271 = f1; height 0.6-4.2 m and distance 3.8-7 m on four cosine cycles', 'Floor ring and floating ring of chase lamps, weighted by the drone\'s height',
                        '20 mm, 270 frames, loops'],
                _names=LEAN)


# =============================================================================== new long shots, batch 2: whip sequences (270)
def o2b_p(t, E=7.0, m=0.35):
    """O2b-4's progress, exact: E x average speed at both ends, a steady m x through the middle."""
    tau = (1 - m) / (2 * (E - m))
    area = m + (E - m) * 2 * tau * (1 - math.exp(-1 / tau))
    k = 1.0 / area
    return k * (m * t + (E - m) * tau * ((1 - math.exp(-t / tau)) + (math.exp(-(1 - t) / tau) - math.exp(-1 / tau))))


@shot('A59', 'Whip Tour', 'KX033', None, 'Nine whip-through set-ups in 270 frames, each a different kind of shot: floor skim, dolly zoom, high, push-in, steep, rear, crane, wide; loops.', mb_pos='START', frames=270, batch='L2')
def A59(M):
    n = 270
    # (az0, sweep, d0, d1, h0, h1, lens0, lens1)
    S = [(120, -70, 6.0, 6.0, 0.4, 0.4, 16, 16), (40, -70, 3.2, 7.0, 1.6, 1.6, 14, 31), (-40, -70, 8.0, 8.0, 7.0, 7.0, 24, 24),
         (-120, -70, 11.0, 6.0, 1.4, 1.4, 28, 28), (-200, -70, 3.4, 3.4, 8.4, 8.4, 20, 20), (-280, -70, 7.5, 7.5, 1.2, 1.2, 35, 35),
         (-360, -70, 5.0, 5.0, 0.25, 0.25, 16, 16), (-440, -70, 7.0, 7.0, 0.6, 4.6, 22, 22), (-520, -70, 9.5, 9.5, 2.4, 2.4, 32, 32)]
    bounds = [1 + 30 * k for k in range(9)] + [n + 1]
    r = SL.orbit_rig(M, az=S[0][0], dist=S[0][2], height=S[0][4], target=(0.0, 0.0, 1.1), lens=S[0][6], shake=True)

    def state(f):
        i, t, L = R11.seg_of(f, bounds)
        a0, sw, d0, d1, h0, h1, l0, l1 = S[i]
        u = R11.inv_s(t, 0.72)
        return dict(az=a0 + sw * u, dist=d0 * (d1 / d0) ** u, h=h0 + (h1 - h0) * u, lens=l0 * (l1 / l0) ** u, lean=-10.0)
    R11.key_orbit_frames(r, n, state, cuts=bounds[1:-1])
    return dict(what='A38-3\'s cut loop as a tour of shot types: nine set-ups of 30 frames, every one whipping round the excavator the same way on an Inverse S, but each a different kind of shot: a floor skim at 16 mm, a dolly zoom, a high angle, a push-in, a steep look down, a rear three-quarter at 35 mm, a skim 25 cm off the floor, a crane up, a wide. Every cut lands mid-whip, the loop point too.',
                recipe=['Nine set-ups of 30 frames, each sweeping 70 deg on an Inverse S (1.7x at the ends, 0.3x in the middle)', 'Lens 14-35 mm, 0.25-8.4 m up, 3.2-11 m out per set-up; one dolly zoom, one push-in, one crane',
                        'Shutter Position Start; 270 frames, loops'],
                _names=LEAN)


@shot('A60', 'Slingshot, Snaps, Blast', 'SCL1000', None, 'One camera, three moves you kept: a slingshot whip, three snaps, then a blast out to 12 m and back, every hand-off at matched speed; loops.', frames=270, batch='L2')
def A60(M):
    r = SL.orbit_rig(M, az=0, dist=3.6, height=0.8, target=(0.1, 0.0, 0.55), lens=22, shake=True)
    orb = [K(1, 0.0, vel=0, out=0.45), K(20, 16.0, vel=0, inn=0.5, out=0.42), K(50, -336.0, vel=-1.2, inn=0.42, out=0.15), K(91, -360.0, vel=-0.2, inn=0.4, out=0.3)]
    snaps, drift = [(100, 108), (130, 138), (160, 168)], -0.2
    step = (-360.0 - drift * (90 - 24)) / 3
    a, fp = -360.0, 91
    for s0, s1 in snaps:
        a += drift * (s0 - fp)
        orb.append(K(s0, a, vel=drift, out=0.3))
        a += step
        orb.append(K(s1, a, vel=drift, inn=0.45))
        fp = s1
    orb += [K(181, -720.0, vel=-0.2, out=0.4), K(226, -900.0, vel=-5.0, inn=0.4, out=0.4), K(271, -1080.0, vel=0, inn=0.45)]
    dis = [K(1, 3.6, vel=0.03, out=0.4), K(20, 7.0, vel=0, inn=0.5, out=0.42), K(50, 3.2, vel=-0.012, inn=0.42, out=0.3), K(91, 4.6, vel=0, inn=0.5, out=0.4)]
    dis += [K(s1, 4.6 - 0.6 * ((k + 1) % 2), vel=0, inn=0.45, out=0.4) for k, (s0, s1) in enumerate(snaps)]
    dis += [K(181, 4.0, vel=0, inn=0.4, out=0.45), K(226, 12.0, vel=0, inn=0.4, out=0.4), K(271, 3.6, vel=0.03, inn=0.5)]
    hei = [K(1, 0.8, vel=0.01, out=0.4), K(20, 1.9, vel=0, inn=0.5, out=0.42), K(50, 0.6, vel=-0.003, inn=0.42, out=0.3), K(91, 1.0, vel=0, inn=0.5, out=0.4)]
    hei += [K(s1, [2.0, 1.0, 1.4][k], vel=0, inn=0.45, out=0.4) for k, (s0, s1) in enumerate(snaps)]
    hei += [K(181, 1.4, vel=0, inn=0.4, out=0.45), K(226, 5.6, vel=0, inn=0.4, out=0.4), K(271, 0.8, vel=0.01, inn=0.5)]
    bk = [K(1, 0.0, vel=0), K(22, 0.0, vel=0, out=0.5), K(36, 24.0, vel=0, inn=0.5, out=0.5), K(56, 0.0, vel=0, inn=0.5)]
    for s0, s1 in snaps:
        bk += [K(s0, 0.0, vel=0, out=0.5), K(s0 + 4, 10.0, vel=0, inn=0.5, out=0.5), K(s1 + 2, 0.0, vel=0, inn=0.5)]
    bk += [K(200, 0.0, vel=0, out=0.5), K(226, 18.0, vel=0, inn=0.5, out=0.5), K(252, 0.0, vel=0, inn=0.5), K(271, 0.0, vel=0)]
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.mover, 'location', 0, dis, deg=False)
    SL.anim(r.mover, 'location', 2, hei, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, bk)
    return dict(what='Three of your keeps run together in one camera, round the loader: A50\'s slingshot (wind up, whip a full turn, brake), then three of A39\'s snaps, then a blast out to 12 m and 5.6 m up that whips a full turn on the way out and dives back in to the start of the slingshot. Each move hands over to the next at the same speed, so there are no stops, and after three turns it loops.',
                recipe=['f1-f91 slingshot (16 deg wind-up, 352 deg whip, drift); f91-f181 three snaps of about 116 deg with drift; f181-f271 a full turn while blasting out to 12 m and back',
                        'Distance 3.2-12 m, height 0.6-5.6 m; bank on the whip, the snaps and the blast', '22 mm, 270 frames, loops (3 turns)'],
                _names=BANK)


@shot('A61', 'Transition Chain', 'JLG450AJ', None, 'Three of the new W moves cut together on their whips: a high whip orbit, a whip crane, a whip slide; the last whips into the first.', mb_pos='START', frames=270, batch='L2')
def A61(M):
    n = 270
    T = Vector((0.4, 0.0, 0.9))
    r = R10.free_rig(M, 26)
    d1 = 13.0

    def state(f):
        k = min(2, max(0, int((f - 1) // 90)))
        t = (f - 1 - 90 * k) / 90.0
        u = o2b_p(min(max(t, -0.05), 1.05)) if 0 <= t <= 1 else (t if t > 1 else t)
        if k == 0:
            a, e = math.radians(-90.0 + 180.0 * u), math.radians(38.0)
            pos = T + Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * d1
        elif k == 1:
            a, e = math.radians(100.0 + 60.0 * u), math.radians(6.0 + 70.0 * u)
            pos = T + Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * 11.0
        else:
            pos = Vector((-9.0, 10.0 - 20.0 * u, 1.5))
        return pos, T - pos, 0.0, 26.0
    key_free_frames(r, n, state, cuts=[91, 181])
    return dict(what='The W moves used the way you described, to cut scenes together: a whip orbit from high (W1), a whip crane up (W5) and a whip slide behind the lift (W9) cut on their whips, so each cut lands where both shots are moving fastest the same way round, and the slide whips back into the orbit at the loop.',
                recipe=['Three set-ups of 90 frames, each on O2b-4\'s timing (7x at the ends, 0.35x in the middle)', 'High orbit -90 -> 90 deg at 38 deg up; crane 6 -> 76 deg while orbiting 100 -> 160; slide 20 m behind the lift',
                        'Shutter Position Start; 26 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A62', 'Crash Zoom Cuts', 'KX033', None, 'Six set-ups: each whips in, crash-zooms onto a part, holds, zooms out and whips away into the next cut; loops.', mb_pos='START', frames=270, batch='L2')
def A62(M):
    n = 270
    r = R10.free_rig(M, 20)
    parts = [Vector(v) for v in [(1.6, -0.2, 0.35), (-1.4, 0.1, 2.1), (-0.9, 0.5, 0.35), (1.1, -0.13, 2.1), (-2.0, 0.0, 1.1), (0.0, -0.1, 0.25)]]
    seats = [(40.0, 7.0, 1.4), (150.0, 7.2, 2.4), (230.0, 6.4, 0.6), (300.0, 7.0, 3.0), (200.0, 6.8, 1.6), (20.0, 6.0, 0.5)]
    home = Vector((0.0, 0.0, 1.1))

    def state(f):
        k = min(5, max(0, int((f - 1) // 45)))
        t = (f - 1 - 45 * k) / 45.0
        az, d, h = seats[k]
        a = math.radians(az + 12.0 * t)
        pos = Vector((d * math.cos(a), d * math.sin(a), h))
        base = (home - pos).normalized()
        right = base.cross(Vector((0, 0, 1))).normalized()
        to_part = (parts[k] - pos).normalized()
        pan_in = (1.0 - sstep(0.0, 0.18, t)) * 38.0
        pan_out = sstep(0.8, 1.0, t) * -38.0
        z = sstep(0.12, 0.2, t) * (1.0 - sstep(0.72, 0.84, t))
        view = base.slerp(to_part, z, base)
        ang = math.radians(pan_in + pan_out)
        view = (view * math.cos(ang) + right * math.sin(ang)).normalized()
        lens = 18.0 + 44.0 * z + 4.0 * math.sin(math.pi * sstep(0.18, 0.3, t)) * z
        return pos, view, 0.0, lens
    key_free_frames(r, n, state, cuts=[1 + 45 * k for k in range(1, 6)])
    return dict(what='A28\'s crash zooms cut like A38: six set-ups round the excavator, each one whips in sideways, crash-zooms onto a part (bucket, cab, track, boom, counterweight, blade) with a little overshoot, holds on it, zooms back out and whips away the same way into the next cut, so the whips carry through every cut and round the loop.',
                recipe=['Six set-ups of 45 frames: whip pan in from 38 deg over 8 frames, lens 18 -> 62 mm in 4 frames onto the part, hold, out, whip pan away over the last 9',
                        'The camera drifts 12 deg round in each set-up', 'Shutter Position Start; 270 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== new long shots, batch 3: drone epics (270)
@shot('A63', 'Dive, Lap and Roll Loop', 'KX033', None, 'A drone loop: dives from 16 m, races a low lap round the excavator with a barrel roll in it, climbs a wide spiral back to the top.', frames=270, batch='L3')
def A63(M):
    pts = [(-16, 8, 15), (-9, 5, 9), (-4, 3.8, 3.6), (0, 4.8, 1.3), (4.8, 3.8, 1.0), (6.4, 0, 0.9), (4.8, -3.8, 0.9), (0, -5.2, 1.0),
           (-4.8, -4.0, 1.2), (-6.6, 0, 1.6), (-4.4, 4.6, 2.6), (1.0, 7.2, 4.0), (7.0, 6.4, 6.2), (10.4, 1.0, 9.0), (8.0, -6.4, 12.0),
           (0.0, -9.6, 14.5), (-10.0, -4.0, 16.0)]
    path = R10.LoopPath(pts)
    z_of = lambda s: path.at(s).z
    s_of = speed_timing(path, lambda s: 0.75 + 0.6 * (1.0 - min(1.0, max(0.0, (z_of(s) - 1.0) / 14.0))))
    C = Vector((0.0, 0.0, 1.1))
    zoom = lambda t: 20.0 + 12.0 * sstep(8.0, 19.0, (path.at(s_of(t)) - C).length)      # longer lens up on the high spiral
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: tuple(C), lens=20, bank_k=0.5, max_bank=28.0, s_of=s_of,
                      roll_fn=roll_keys_fn([(0.36, 0.48, 1)], 270, 0.0), lens_fn=zoom)
    return dict(what='A full drone loop in one take: it drops from 16 m behind the excavator, pulls out low and races a lap round it at 1 m, rolling right over halfway round, then climbs away on a wide rising spiral back up to where it started, slower as it climbs and fastest at the bottom.',
                recipe=[f'Closed path {r.path_length:.0f} m from 0.9 m to 16 m up; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, faster low, slower high', 'One full barrel roll on the low lap; natural bank',
                        'Lens 20 mm low, lengthening to 32 mm up on the high spiral', '270 frames, loops'],
                _names=FPV_NAMES)


@shot('A64', 'Boom Climb Vortex', 'KX033', None, 'A34 into A40: shoots up the boom from the floor, crests over the cab, spirals back down round the excavator in a tightening vortex and skims back to the start.', frames=270, batch='L3')
def A64(M):
    pts = [(3.2, -2.4, 0.5), (1.8, -1.8, 1.4), (0.8, -1.6, 3.0), (-0.4, -1.6, 4.6), (-1.8, -1.0, 6.2), (-3.0, 1.2, 7.8), (-1.0, 4.4, 9.2),
           (5.0, 8.6, 9.2), (11.0, 1.0, 8.4), (8.6, -7.6, 7.2), (1.0, -10.0, 6.0), (-6.6, -6.4, 4.8), (-8.0, 1.6, 3.8), (-3.6, 6.6, 2.8),
           (3.4, 6.4, 1.9), (6.6, 1.0, 1.2), (5.2, -2.6, 0.7)]
    path = R10.LoopPath(pts)
    s_of = speed_timing(path, lambda s: 0.8 + 0.5 * bump(s, 0.15, 0.12) + 0.3 * bump(s, 0.85, 0.15))
    r = R11.fpv_loop2(M, pts, 270, look_ahead_aim((0.0, 0.0, 1.2), sigma=4.0), lens=20, bank_k=0.5, max_bank=28.0, s_of=s_of, dir_sigma=2.5)
    return dict(what='Two keeps in one loop: like A34 it shoots up beside the arm from floor level, climbs past the boom and crests over the cab, then like A40 it spirals back down round the excavator in a tightening vortex, from 11 m out and 9 m up to 5 m and 1 m, and skims round into the start of the climb.',
                recipe=[f'Closed path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, fastest up the boom and at the bottom of the vortex', 'Looks at the excavator, yawing smoothly round when right over it; natural bank',
                        '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A65', 'Slalom Loop', 'JLG450AJ', None, 'A drone lap that weaves in close and out wide three times round the lift, low when close, high when wide, banking hard each way.', frames=270, batch='L3')
def A65(M):
    pts = []
    for k in range(18):
        a = TWO_PI * k / 18.0
        rad = 7.4 + 3.0 * math.cos(3 * a)
        pts.append((rad * math.cos(a) * 1.15, rad * math.sin(a) * 0.9, 2.6 + 1.6 * math.cos(3 * a)))
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: (0.4, 0.0, 1.0), lens=20, bank_k=0.55, max_bank=30.0, corner=0.3)
    return dict(what='A slalom round the lift: on one lap the drone weaves in to 4.4 m and out to 10 m three times, diving low on every swing in and climbing on every swing out, banking hard into each turn, so the lift swells and shrinks and the horizon rocks with the weave.',
                recipe=[f'Closed path {r.path_length:.0f} m, three lobes; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'Height 1.0-4.2 m with the weave; natural bank up to 30 deg', '20 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A66', 'Dronie and Back', 'SCL1000', None, 'A35 as a loop: blasts back and up from the bucket to 19 m, the lens lengthening as it goes, swings round high, then spirals back down in to the bucket.', frames=270, batch='L3')
def A66(M):
    pts = [(2.8, 0.4, 0.8), (5.4, 0.8, 1.8), (9.6, 1.4, 4.0), (14.6, 1.6, 6.8), (18.6, -1.4, 8.6), (17.0, -8.6, 9.0), (10.0, -14.0, 8.2),
           (1.4, -14.0, 7.0), (-7.4, -8.6, 5.4), (-8.6, 0.0, 3.6), (-4.6, 5.2, 2.2), (0.8, 5.2, 1.3), (4.2, 2.6, 0.9)]
    path = R10.LoopPath(pts)
    s_of = speed_timing(path, lambda s: 0.7 + 0.9 * bump(s, 0.1, 0.12) + 0.4 * bump(s, 0.85, 0.12))
    C = Vector((0.2, 0.0, 0.5))
    zoom = lambda t: 20.0 + 14.0 * sstep(5.0, 17.0, (path.at(s_of(t)) - C).length)       # the lens lengthens as it flies out
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: tuple(C), lens=20, bank_k=0.45, max_bank=26.0, s_of=s_of, lens_fn=zoom)
    return dict(what='The dronie that comes back: from right at the bucket the drone blasts straight back and up to 19 m out and 9 m high, the loader shrinking away while the lens quietly lengthens, swings round high above the floor, then spirals back down and in, landing close at the bucket just as the next blast begins.',
                recipe=[f'Closed path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, fastest on the blast out and the last dive in', 'Looks at the loader the whole way; natural bank',
                        'Lens 20 mm close, lengthening to 34 mm out at the far end so the loader stays readable', '270 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== new long shots, batch 4: close and wide (270)
@shot('A67', 'Push Past and Pull Wide', 'SCL1000', None, 'A loop that skims past the bucket and down the side at half a metre on 14 mm, then swings out wide on a longer lens, the loader holding its size.', frames=270, batch='L4')
def A67(M):
    pts = [(5.4, 2.2, 0.7), (2.8, 1.1, 0.6), (1.4, 0.95, 0.55), (0.0, 1.05, 0.65), (-1.6, 1.1, 0.75), (-3.2, 1.8, 0.95), (-6.0, 3.4, 1.6),
           (-10.0, 2.0, 2.6), (-11.0, -4.0, 3.4), (-6.0, -9.0, 3.6), (2.0, -10.0, 3.2), (9.0, -6.0, 2.4), (10.0, 0.0, 1.6), (8.4, 2.6, 1.0)]
    path = R10.LoopPath(pts)
    near = lambda s: (path.at(s) - Vector((0.1, 0.0, 0.6))).length
    s_of = speed_timing(path, lambda s: 0.35 + 0.12 * near(s))
    C = Vector((0.1, 0.0, 0.6))
    r = R11.fpv_loop2(M, pts, 270, lambda fr, pos, tan: tuple(C), lens=14, bank_k=0.4, max_bank=22.0, s_of=s_of, dir_sigma=4.0)
    D = {f: (r.pos_at[f] - C).length for f in range(1, 271)}
    d0 = min(D.values())
    lens = lambda d: max(14.0, min(40.0, 14.0 * (d / max(d0, 1.0)) ** 0.8))
    lk = [K(f, lens(D[f]), interp='LINEAR') for f in range(1, 271)]
    SL.anim(r.cam.data, 'lens', 0, [K(0, lens(D[270]), interp='LINEAR')] + lk + [K(271, lens(D[1]), interp='LINEAR')], deg=False)
    return dict(what='A45 and A44 in one loop: the 14 mm lens skims past the bucket corner and down the side of the loader half a metre off, slow and close, then the drone swings out to 11 m and the lens lengthens to 40 mm as it goes, so the loader stays about the same size while the perspective flattens out, and it swings back in for the next skim.',
                recipe=[f'Closed path {r.path_length:.0f} m, 0.5 m off the bucket and side at its closest, 11 m at its widest; slower close, faster wide',
                        'Lens follows the distance (14 -> 40 mm, a partial dolly zoom); view smoothed', '270 frames, loops'],
                _names=FPV_NAMES)


@shot('A68', 'Track to Top Loop', 'KX033', None, 'Creeps along the track at 25 cm, shoots up past the bucket, circles high above looking down, and drops back to the track.', frames=270, batch='L4')
def A68(M):
    pts = [(-5.2, 1.3, 0.25), (-3.4, 1.28, 0.25), (-1.4, 1.28, 0.25), (0.6, 1.3, 0.3), (2.8, 1.6, 0.8), (4.6, 1.4, 2.6), (5.6, -0.6, 5.0),
           (4.6, -4.6, 7.4), (0.0, -7.6, 8.6), (-5.4, -5.6, 8.4), (-8.0, -0.6, 7.0), (-8.6, 3.4, 4.6), (-7.6, 3.0, 2.0), (-6.4, 1.8, 0.6)]
    path = R10.LoopPath(pts)
    s_of = speed_timing(path, lambda s: 0.25 + 1.0 * min(1.0, path.at(s).z / 3.0))
    r = R11.fpv_loop2(M, pts, 270, look_ahead_aim((0.0, 0.0, 1.0), sigma=7.0), lens=18, bank_k=0.45, max_bank=26.0, s_of=s_of, dir_sigma=3.0)
    return dict(what='Close and far in one loop: the camera creeps along the left track 25 cm off the floor, slow, then shoots up past the bucket and climbs into a high circle 8 m above, looking down on the whole excavator, and drops back down behind it onto the track.',
                recipe=[f'Closed path {r.path_length:.0f} m from 0.25 m to 8.6 m up; creeps along the track, fast through the climb and the drop', 'Looks at the excavator, yawing smoothly round when right over it; natural bank',
                        '18 mm, 270 frames, loops'],
                _names=FPV_NAMES)


@shot('A69', 'Dolly Zoom Snaps', 'JLG450AJ', None, 'Six snaps round the lift; each hold is a slow dolly zoom out, each snap springs it back in; loops.', frames=270, batch='L4')
def A69(M):
    n = 270
    snaps = [(4 + 45 * k, 13 + 45 * k) for k in range(6)]
    drift = 0.2
    step = (360.0 - drift * n) / 6.0
    T = Vector((0.4, 0.0, 1.0))
    r = SL.orbit_rig(M, az=0, dist=5.0, height=1.4, target=tuple(T), lens=14, shake=True)

    def u(f):
        x = (f - 1) % 45
        if 3 <= x <= 12:
            return 1.0 - sstep(3.0, 12.0, x)                   # the snap springs the dolly zoom back in
        xh = x - 12 if x > 12 else x + 33
        return sstep(0.0, 36.0, xh)                           # the hold pulls slowly back out

    def state(f):
        az = drift * (f - 1) + sum(step * sstep(s0, s1, f) for s0, s1 in snaps)
        z = u(f)
        d = 5.0 * (10.0 / 5.0) ** z
        x = (f - 1) % 45
        return dict(az=az, dist=d, h=1.4 + 0.8 * z, lens=14.0 * d / 5.0, lean=-9.0 * math.sin(math.pi * min(1.0, max(0.0, (x - 3) / 10.0))))
    R11.key_orbit_frames(r, n, state)
    return dict(what='Snaps and dolly zooms together: through every hold the camera slowly pulls back from 5 m to 10 m while the lens zooms in to match, so the lift holds its size and the floor and the dark behind it flatten out; then the snap whips it 58 deg round and springs it back in to 5 m on 14 mm. Six snaps make one turn and it loops.',
                recipe=[f'Six snaps of {step:.1f} deg every 45 frames (9-frame snaps, smoothstep), drift 0.2 deg/frame', 'Through each hold: distance 5 -> 10 m and lens 14 -> 28 mm (dolly zoom), springing back during the snap', '270 frames, loops'],
                _names=LEAN)


@shot('A70', 'Skim and Rise Loop', 'KX033', None, 'Skims the floor toward the excavator at 30 cm, rises over the front and the cab, dives down behind, skims away and swings round wide to the start.', frames=270, batch='L4')
def A70(M):
    pts = [(18.0, 2.0, 0.3), (12.0, 1.4, 0.3), (7.0, 0.6, 0.45), (3.8, 0.0, 1.8), (1.6, -0.6, 4.4), (-1.4, -0.4, 5.4), (-4.0, 0.0, 3.6),
           (-6.6, 0.4, 1.0), (-10.0, 0.8, 0.5), (-14.0, -1.6, 0.6), (-16.5, -7.5, 1.8), (-9.0, -13.5, 2.4), (4.5, -13.5, 2.0), (15.0, -7.5, 1.0)]
    path = R10.LoopPath(pts)
    s_lap = R10.loop_timing(path, 0.4)
    C = Vector((0.0, 0.0, 1.2))
    zoom = lambda t: 18.0 + 12.0 * sstep(7.0, 16.0, (path.at(s_lap(t)) - C).length)      # longer lens on the far skim and the wide swing
    r = R11.fpv_loop2(M, pts, 270, look_ahead_aim(tuple(C)), lens=18, bank_k=0.45, max_bank=26.0, corner=0.4, dir_sigma=2.5, lens_fn=zoom)
    return dict(what='A23\'s rise-over as a drone loop: the drone skims straight at the excavator 30 cm off the floor, pulls up over the bucket and the boom, crosses over the cab, the camera yawing round to keep it in view, dives down behind to half a metre and skims away, then swings round wide and low to line up the next run.',
                recipe=[f'Closed path {r.path_length:.0f} m from 0.3 m to 5.4 m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'Looks at the excavator, yawing smoothly round when right over it; natural bank',
                        'Lens 18 mm close, lengthening to 30 mm on the far skim and the wide swing', '270 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== new long shots, batch 5: light shows (360)
@shot('A71', 'Night Show', 'KX033', None, '360 frames: torchlight in the dark, a runway of floor lights, pillars rising round the excavator, a light-chase lap, then it all sinks away.', frames=360, batch='L5')
def A71(M):
    dark()
    R8.runway_stage()
    n = 360
    pts = [(-70, 0.6, 1.2), (-50, 0.4, 0.9), (-32, 0.3, 0.8), (-18, 0.4, 1.0), (-9.5, -1.0, 1.3), (-5.8, -4.6, 1.5), (0.0, -6.6, 1.7),
           (5.8, -4.6, 1.9), (6.8, 0.0, 2.0), (5.0, 4.8, 2.0), (0.0, 6.8, 1.9), (-5.0, 4.8, 1.8), (-6.8, 0.0, 1.8), (-5.0, -4.8, 1.9),
           (0.0, -7.0, 2.4), (6.0, -8.0, 3.6), (14.0, -12.0, 6.0), (26.0, -18.0, 9.0), (42.0, -26.0, 13.0)]
    A = A_(n)
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=1.0 * A, out=0.3), K(150, 0.4, vel=0.85 * A, inn=0.35, out=0.35), K(290, 0.83, vel=0.8 * A, inn=0.35, out=0.35),
                               K(360, 1.0, vin=1.5 * A, inn=0.3)], lambda fr, pos, tan: (0.0, 0.0, 1.1), n=n, lens=20, bank_k=0.45, max_bank=24.0)
    torch = R11.flashlight(r.cam, energy=1800.0)
    xs = {f: r.pos_at[f].x for f in range(0, n + 2)}
    runway_pairs(M, xs, n, [-44.0, -38.0, -32.0, -26.0, -20.0, -14.0])
    f_top = next(f for f in range(1, n + 1) if xs[f] >= -11.0)
    # once the room lights are up the torch drops to a quarter, so the machine is lit by the pillars, not burnt out
    for ob, e in ((torch, 1800.0), (bpy.data.objects['L_TorchSpill'], 1800.0 * 0.12)):
        SL.anim(ob.data, 'energy', 0, [K(1, e, interp='LINEAR'), K(f_top - 4, e, interp='LINEAR'), K(f_top + 12, 0.25 * e, interp='LINEAR'),
                                       K(298, 0.25 * e, interp='LINEAR'), K(316, e, interp='LINEAR'), K(n + 1, e, interp='LINEAR')], deg=False)
    ring = R11.ring(8, 3.4, a0=22.5)
    for j, (x, y, z) in enumerate(ring):
        R11.pool(M, f'L_Base{j}', x, y, f_top - 2, energy=100.0, f_off=318 + j)
        R11.light_pillar(M, f'L_Pillar{j}', x, y, f_top + (j % 4), h=3.0, energy=95.0, f_down=300 + 2 * j, fall=6)
    az = {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(0, n + 2)}
    R11.chase_lamps(M, R11.ring(12, 2.4, a0=15.0), unwrap(az), n, E=110.0, weight=lambda i, f: 1.0 if f_top <= f <= 300 else 0.0)
    return dict(what='A light show in one flight: in a dark room the drone\'s torch is the only light as it comes in from 70 m, then floor lights pop on down a runway ahead of it, a ring of pillars shoots up round the excavator as it arrives, and it laps the machine with an inner ring of lights chasing it round. Then the pillars sink one by one, the lights go out and it climbs away by torchlight into the dark.',
                recipe=[f'Smooth {r.path_length:.0f} m path: runway, a lap and a quarter 6.8 m out, climb out to 13 m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', f'Runway pairs; eight 3 m pillars from f{f_top}; twelve chase lamps on a 2.4 m circle during the lap; everything down by f325',
                        'Torch on the camera throughout, dimmed to a quarter while the room lights are up; 20 mm, 360 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A72', 'Strobe Cut Show', 'JLG450AJ', None, '360 frames: twelve whip-through set-ups round the lift, each cut a strobe flash, each set-up flickering on and off; loops.', mb_pos='START', frames=360, batch='L5')
def A72(M):
    dark()
    looks = [((175, 95), (14, 14), (10.5, 10.5), (0.0, 1.2), 24), ((80, 0), (48, 26), (13.0, 9.6), (1.2, 1.0), 20), ((-15, -95), (5, 5), (8.2, 8.2), (0.8, 1.0), 18),
             ((-110, -190), (26, 16), (11.0, 9.6), (-1.2, 1.4), 24), ((150, 70), (4, 4), (8.6, 8.6), (1.6, 0.8), 18), ((55, -25), (36, 20), (12.0, 10.0), (0.0, 1.2), 22),
             ((-40, -120), (10, 10), (9.0, 9.0), (2.0, 0.9), 20), ((-135, -215), (60, 34), (12.0, 10.0), (0.0, 1.0), 24), ((130, 50), (6, 6), (7.6, 7.6), (-0.6, 1.0), 16),
             ((35, -45), (22, 12), (10.0, 9.0), (0.6, 1.4), 28), ((-60, -140), (40, 18), (12.0, 9.4), (-1.0, 1.0), 20), ((-155, -235), (8, 8), (8.8, 8.8), (0.4, 1.0), 18)]
    setups = [(1 + 30 * i, 30 * (i + 1), a, e, d, t, ln, (12, 3)) for i, (a, e, d, t, ln) in enumerate(looks)]
    R10.whip_cuts(M, setups, strength=2, lens0=24)
    E = 700.0
    for side, L in strobe_lights_only(M):
        seq = {1: 1.0}
        for i, (f0, f1, *_) in enumerate(setups):
            seq[f0] = 1.0
            seq[f0 + 1] = 0.0
            seq[f0 + (3 if side == 'L' else 4)] = 1.0
            seq[f0 + (4 if side == 'L' else 5)] = 0.0
            seq[f0 + 6] = 1.0 if i % 3 != 2 else 0.0
            if i % 3 == 2:
                for j, f in enumerate(range(f0 + 7, f1 - 6, 3)):
                    if (j % 2 == 0) == (side == 'L'):
                        seq[f], seq[f + 1] = 1.0, 0.0
            seq[f1 - 5] = 0.0
            seq[f1 - (3 if side == 'L' else 2)] = 1.0
            seq[f1 - (2 if side == 'L' else 1)] = 0.0
        SL.anim(L.data, 'energy', 0, [K(f, E * seq[f], interp='CONSTANT') for f in sorted(seq)], deg=False)
    return dict(what='The strobe cut loop at full length: twelve whip-through set-ups round the lift at every height and lens, the light cut with the picture: each cut is a flash, each set-up flickers on and holds, and every third set-up is lit only by strobes, before it whips out into the next flash.',
                recipe=['Twelve set-ups of 30 frames on Inverse S 2, all sweeping the same way', 'Four disks: flash on every cut, flicker on, solid (every third set-up strobing instead), flicker off',
                        'Shutter Position Start; 360 frames, loops'],
                _names=BANK)


@shot('A73', 'Pillar Orbit', 'SCL1000', None, '360 frames, two and a half laps: floor lights come on as the camera passes, then climb into pillars as it passes again, then sink and go out.', frames=360, batch='L5')
def A73(M):
    dark()
    R8.runway_stage()
    n = 360
    r = SL.orbit_rig(M, az=0, dist=5.6, height=1.2, target=(0.1, 0.0, 0.6), lens=20, shake=True)
    azf = lambda f: 900.0 * (f - 1) / n
    R11.key_orbit_frames(r, n, lambda f: dict(az=azf(f), dist=5.6 + 0.6 * math.cos(TWO_PI * 2.5 * (f - 1) / n), h=1.2 + 0.5 * math.sin(TWO_PI * 2.5 * (f - 1) / n), lean=-10.0))
    az = {f: azf(f) for f in range(0, n + 2)}
    for j, (x, y, z) in enumerate(R11.ring(10, 3.0, a0=18.0)):
        phi = math.degrees(math.atan2(y, x)) % 360.0
        hits = sorted(R11.crossings(az, n, phi))
        f_on, f_up = int(math.ceil(hits[0])), int(math.ceil(hits[1]))
        f_dn = int(math.ceil(hits[2])) if len(hits) > 2 else 330
        R11.pool(M, f'L_Base{j}', x, y, f_on, energy=150.0, f_off=min(f_dn + 8, 355))
        R11.light_pillar(M, f'L_Pillar{j}', x, y, f_up, h=2.6, energy=110.0, f_down=min(f_dn, 348), fall=6, face=(0.1, 0.0))
    return dict(what='A18d and the new pillars on one orbit: in the dark, the floor lights come on one by one as the camera passes them on the first lap; on the second lap each one shoots up into a pillar as the camera comes round to it again; on the last half lap the pillars sink back as it passes and the lights go out behind it, back to black.',
                recipe=['Orbit 0 -> 900 deg (two and a half laps) Linear, 5-6.2 m out, 0.7-1.7 m up', 'Ten floor lamps on a 3 m circle: on at the first pass, 2.6 m pillars at the second, sinking and off at the third',
                        '20 mm, 360 frames, loops through black'],
                _names=LEAN)


@shot('A74', 'Searchlight Rush', 'KX033', None, '360 frames: a searchlight hunts across the dark floor and finds the excavator, the drone rushes in, pillars rise, a lap, then the lights die and it pulls away.', frames=360, batch='L5')
def A74(M):
    dark()
    R8.runway_stage()
    n = 360
    pts = [(-17, 9, 10), (-15, 8, 9), (-12, 6.4, 6.6), (-9, 4.6, 3.6), (-6.6, 3.2, 1.8), (-2.4, 6.0, 1.6), (3.4, 6.4, 1.6), (6.8, 2.4, 1.7),
           (6.0, -3.0, 1.8), (1.6, -6.6, 1.9), (-4.0, -6.0, 2.0), (-7.0, -1.6, 2.4), (-10.0, 3.0, 3.6), (-14.0, 6.0, 6.0), (-17.0, 8.0, 8.0), (-19.0, 9.0, 10.0)]
    A = A_(n)
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=0.15 * A, out=0.4), K(96, 0.05, vel=0.5 * A, inn=0.4, out=0.3), K(150, 0.3, vel=1.4 * A, inn=0.35, out=0.35),
                               K(300, 0.84, vel=0.9 * A, inn=0.35, out=0.35), K(360, 1.0, vin=0.5 * A, inn=0.35)],
                      lambda fr, pos, tan: (0.0, 0.0, 1.0), n=n, lens=22, bank_k=0.45, max_bank=24.0)
    beam = R6.spot('L_Search', M.to_world((-18.0, -14.0, 20.0)), 0.0, 14.0, blend=0.2, soft=0.3)
    track = [(1, (-6.0, 7.0)), (30, (-2.0, -7.0)), (55, (6.0, -3.0)), (75, (3.0, 5.0)), (92, (0.0, 0.0))]
    keys = {0: [], 1: [], 2: []}
    for f in range(1, n + 2):
        if f <= 92:
            for (fa, pa), (fb, pb) in zip(track, track[1:]):
                if fa <= f <= fb:
                    w = sstep(fa, fb, f)
                    tgt = (pa[0] + (pb[0] - pa[0]) * w, pa[1] + (pb[1] - pa[1]) * w)
                    break
        else:
            tgt = (0.0, 0.0)
        aim = M.to_world((tgt[0], tgt[1], 0.0))
        q = (aim - beam.location).to_track_quat('-Z', 'Y').to_euler()
        for k in range(3):
            keys[k].append(K(f, q[k], interp='LINEAR'))
    for k in range(3):
        SL.anim(beam, 'rotation_euler', k, keys[k], deg=False)
    E = 160000.0
    SL.anim(beam.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT'), K(4, E, interp='CONSTANT'), K(5, 0.15 * E, interp='CONSTANT'), K(6, E, interp='CONSTANT'),
                                     K(140, E, interp='LINEAR'), K(166, 0.3 * E, interp='CONSTANT'),
                                     K(300, 0.0, interp='CONSTANT'), K(302, 0.3 * E, interp='CONSTANT'), K(303, 0.0, interp='CONSTANT')], deg=False)
    for j, (x, y, z) in enumerate(R11.ring(8, 3.4, a0=22.5)):
        R11.pool(M, f'L_Base{j}', x, y, 140 + j, energy=100.0, f_off=312)
        R11.light_pillar(M, f'L_Pillar{j}', x, y, 146 + j, h=3.0, energy=95.0, f_down=296 + j, fall=6)
    return dict(what='A searchlight hunt into a light show: a hard beam from high up sweeps across the dark floor, hunting, and locks onto the excavator; the drone, hovering high in the dark, rushes in down the beam, the floor lights and pillars come up round the machine as it arrives, it laps it once in full light, then the pillars sink, the searchlight dies and the drone pulls back out into the black.',
                recipe=['Searchlight: a 14 deg spot 30 m away, sweeping f4-f92 and locking on, backing off to 30 % as the pillars rise; off at f300', f'Drone path {r.path_length:.0f} m: hovers in slowly, rushes in from f96, laps, pulls out; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s',
                        'Eight floor lamps and 3 m pillars from f140, sinking from f296; 22 mm, 360 frames, loops through black'],
                _names=FPV_NAMES)


# =============================================================================== new long shots, batch 6: flight sequences (360)
@shot('A75', 'Grand Tour', 'KX033', None, '360 frames of drone: a dive, a fast low lap, a slow push past the bucket, a wide carve out to 18 m, a climb back to the top; loops.', frames=360, batch='L6')
def A75(M):
    pts = [(-14, 9, 14), (-8, 5.6, 8), (-4, 4.4, 3.0), (0.6, 5.0, 1.2), (5.0, 3.4, 1.0), (6.6, -0.4, 0.9), (4.6, -2.4, 0.8), (2.4, -1.25, 0.7),
           (0.6, -1.35, 0.75), (-1.4, -1.45, 0.8), (-3.6, -1.9, 0.9), (-6.4, -4.4, 1.6), (-8.4, -9.6, 3.0), (-14.0, -10.0, 5.0), (-18.0, -2.0, 8.0),
           (-17.0, 6.0, 11.0)]
    path = R10.LoopPath(pts)
    s_push = min((i / 400.0 for i in range(400)), key=lambda s: (path.at(s) - Vector((1.4, -1.3, 0.72))).length)
    s_of = speed_timing(path, lambda s: 1.0 - 0.6 * bump(s, s_push, 0.08) + 0.25 * bump(s, 0.1, 0.1))
    C = Vector((0.0, 0.0, 1.1))
    zoom = lambda t: 20.0 + 12.0 * sstep(8.0, 19.0, (path.at(s_of(t)) - C).length)      # longer lens on the wide carve and the climb
    r = R11.fpv_loop2(M, pts, 360, look_ahead_aim(tuple(C), sigma=5.0), lens=20, bank_k=0.5, max_bank=28.0, s_of=s_of, dir_sigma=2.5, lens_fn=zoom)
    return dict(what='A tour of the drone moves you have kept, in one loop: it dives in from 14 m behind the excavator, races low down the left side and round the front at 1 m, slows right down to skim back past the bucket and along the tracks 70 cm off, then sweeps out in a wide carve and climbs back round to the top for the next dive.',
                recipe=[f'Closed path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, slowest past the bucket', 'Looks at the excavator the whole way; natural bank',
                        'Lens 20 mm close, lengthening to 32 mm on the wide carve and the climb', '360 frames, loops'],
                _names=FPV_NAMES)


@shot('A76', 'Snap Spiral', 'SCL1000', None, '360 frames: twelve snaps make two turns round the loader, climbing from 0.6 m to 3.6 m and back down, each landing on a lens punch; loops.', frames=360, batch='L6')
def A76(M):
    hs = [0.6, 1.1, 1.6, 2.1, 2.6, 3.1, 3.6, 3.1, 2.6, 2.1, 1.6, 1.1, 0.6]
    ds = [4.6, 4.2, 4.8, 4.4, 5.0, 4.6, 5.4, 4.6, 5.0, 4.4, 4.8, 4.2, 4.6]
    r, snaps, step = R11.punch_loop(M, 360, 12, 2, 0.0, 4.6, 0.6, (0.1, 0.0, 0.6), 20.0, 30.0, dist_steps=ds, h_steps=hs)
    return dict(what='A39 as a spiral: twelve snaps that go twice round the loader, every snap stepping the camera up half a metre, from 0.6 m to 3.6 m over the first turn, then back down over the second, each one landing on a punch from 20 to 30 mm. It ends where it started.',
                recipe=[f'Twelve snaps of {step:.1f} deg every 30 frames; two turns, keyed to f361 = f1 + 720', 'Height 0.6 -> 3.6 -> 0.6 m in steps, distance 4.2-5.4 m; lens punch on every snap', '360 frames, loops'],
                _names=BANK)


@shot('A77', 'Rollercoaster Grand', 'JLG450AJ', None, '360 frames: three rollercoaster laps round the lift, slowing on the logo every lap, with two barrel rolls on the high crests; loops.', frames=360, batch='L6')
def A77(M):
    n = 360
    r = SL.orbit_rig(M, az=200, dist=8.5, height=4.0, target=(0.4, 0, 1.0), lens=20, shake=True)
    az = lambda p: 200.0 + 1080.0 * p + 43.0 * math.sin(6 * math.pi * (p - 0.1481))
    rf = roll_keys_fn([(0.35, 0.45, 1), (0.75, 0.85, 1)], n, 0.0)
    R11.key_orbit_frames(r, n, lambda f: dict(az=az((f - 1) / n), dist=8.6 + 1.9 * math.cos(TWO_PI * 5 * (f - 1) / n), h=4.2 + 3.4 * math.cos(TWO_PI * 5 * (f - 1) / n),
                                              lean=-12.0 - 9.0 * math.sin(TWO_PI * 5 * (f - 1) / n) + rf((f - 1) / n)))
    return dict(what='The rollercoaster at full length: three laps round the lift, cresting five times at 7.6 m and diving to 0.8 m, slowing to a crawl each time it swings behind the lift onto the JLG logo and racing round the front, with a full barrel roll on two of the crests.',
                recipe=['Orbit three laps with a speed ramp, slowest behind the lift each lap (A47-1)', 'Height 0.8-7.6 m and distance 6.7-10.5 m on five cosine cycles; lean 3-21 deg',
                        'Two full rolls on high crests; 20 mm, 360 frames, loops'],
                _names=LEAN)


@shot('A78', 'Vortex and Dronie Loop', 'SCL1000', None, '360 frames: spirals in from 16 m to a low close lap, then blasts straight out to 20 m and swings round high into the next spiral; loops.', frames=360, batch='L6')
def A78(M):
    pts = []
    for k in range(13):
        a = TWO_PI * k / 6.5
        rad = 16.0 * (4.4 / 16.0) ** (k / 12.0)
        pts.append((rad * math.cos(a), rad * math.sin(a), 9.0 * (1.0 / 9.0) ** (k / 12.0)))
    pts += [(4.4 * math.cos(TWO_PI * 13 / 6.5 + 0.9), 4.4 * math.sin(TWO_PI * 13 / 6.5 + 0.9), 0.9), (6.4, 2.4, 1.6), (12.0, 3.4, 4.6), (19.0, 3.0, 9.0),
            (22.0, -4.0, 11.0), (19.0, -11.0, 10.4)]
    path = R10.LoopPath(pts)
    s_of = speed_timing(path, lambda s: 0.8 + 0.6 * bump(s, 0.84, 0.08))
    C = Vector((0.1, 0.0, 0.6))
    zoom = lambda t: 20.0 + 14.0 * sstep(6.0, 19.0, (path.at(s_of(t)) - C).length)
    r = R11.fpv_loop2(M, pts, 360, lambda fr, pos, tan: tuple(C), lens=20, bank_k=0.5, max_bank=28.0, s_of=s_of, lens_fn=zoom)
    return dict(what='A40 and A35 joined into a loop: the drone spirals in on a tightening vortex from 16 m out and 9 m up down to 4.4 m and 1 m off the floor, banking into the turn, laps close and low, then blasts straight back out to 20 m and 9 m up and swings round high into the top of the next spiral.',
                recipe=[f'Closed path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, fastest on the blast out', 'Vortex: two turns, radius and height in ratio space; natural bank',
                        'Lens 20 mm close, lengthening to 34 mm on the far legs', '360 frames, loops'],
                _names=FPV_NAMES)


ORDER = ['A39-9', 'A39-10', 'A39-11', 'A39-12', 'A44-4', 'A44-5', 'A44-6', 'A44-7', 'A49-1', 'A49-2', 'A49-3', 'A49-4',
         'A51-2', 'A51-3', 'A51-4', 'A51-5', 'A51-6', 'A51-7', 'A51-8', 'A51-9', 'A52-1', 'A52-2', 'A52-3', 'A52-4', 'A52-5', 'A52-6', 'A52-7', 'A52-8',
         'A55', 'A56', 'A57', 'A58', 'A59', 'A60', 'A61', 'A62', 'A63', 'A64', 'A65', 'A66', 'A67', 'A68', 'A69', 'A70',
         'A71', 'A72', 'A73', 'A74', 'A75', 'A76', 'A77', 'A78']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
