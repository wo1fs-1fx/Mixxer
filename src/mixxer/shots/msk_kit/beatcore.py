"""
beatcore.py - beat-synced cut shots for music edits (round 13): pure Python, no bpy, so the same code runs in Blender
and in checks.

At 24 fps a beat lasts 1440 / bpm frames: 24 at 60 bpm, 12 at 120, 6 at 240, and a 4/4 bar four times that. Frame 1 is
the downbeat of bar 1 and every set-up starts on a beat, so every cut lands exactly on a beat (the cut frame is the first
frame of the new set-up). Every set-up whips in and out at the C shots' whip speed (14.2 deg/frame on the cut frames,
4.35-frame decay), the first starts at -90 deg and the last ends at +90 deg, so these cut into each other and into any C
shot on a bar line. On top of the cuts, accents on chosen beats: a lens punch (a quick zoom in that falls back), a dolly
push, or a snap round the orbit, each peaking on its beat frame.
"""
import math
from . import cutcore as CC

FPS = 24.0


def beat_len(bpm):
    """Frames per beat at 24 fps."""
    return 60.0 * FPS / bpm


def beat_frame(bpm, k):
    """Frame number of beat k (0 = the downbeat of bar 1 on frame 1)."""
    return 1.0 + k * beat_len(bpm)


def setup_az(f, a0, nf, th0, wmid=None):
    """Azimuth inside a set-up covering frames a0 .. a0 + nf - 1: the C shots' whip in and out on a steady middle
    speed wmid (O2b-4's 0.71 deg/frame drift when None)."""
    w = CC.WM if wmid is None else wmid
    A = (CC.WE - w) * CC.TAUF
    b0 = a0 + nf - 1
    return th0 + w * (f - a0) + A * ((1 - math.exp(-(f - a0) / CC.TAUF)) + (math.exp(-(b0 - f) / CC.TAUF) - math.exp(-(nf - 1) / CC.TAUF)))


def setup_sweep(nf, wmid=None):
    return setup_az(nf, 1, nf, 0.0, wmid)


def snaps(f, frames, amount, width=1.3):
    """Smooth steps of `amount` deg centred on each frame in `frames` (logistic, about 4 * width frames long)."""
    return sum(amount / (1.0 + math.exp(-(f - c) / width)) for c in frames)


def pulse(f, at, decay, attack=1.0):
    """0 before the accent, rising over `attack` frames to 1 exactly on frame `at`, then falling away exponentially."""
    if f < at - attack:
        return 0.0
    if f < at:
        u = (f - (at - attack)) / attack
        return u * u * (3 - 2 * u)
    return math.exp(-(f - at) / decay)


def plan_az0(nfs, wmids, extra=None, k=None, jump_range=(20.0, 100.0), dirs=None):
    """Start azimuths for set-ups of lengths nfs so the first starts at -90, the last ends at +90 + 360 k, and every
    cut jumps the same amount forward round the orbit (never back, so no cut repeats the view it came from).
    extra: more rotation inside each set-up (its snaps). dirs: +1 / -1 per set-up (round 14: a set-up can whip the
    other way round, for ping-pong cuts); the azimuths returned are where each set-up starts."""
    dirs = dirs or [1] * len(nfs)
    sweeps = [dirs[i] * (setup_sweep(nf, w) + (extra[i] if extra else 0.0)) for i, (nf, w) in enumerate(zip(nfs, wmids))]
    gaps = len(nfs) - 1
    if gaps == 0:
        return [CC.TH0], 0.0
    if k is None:
        lo, hi = jump_range
        mid = 0.5 * (lo + hi)
        cands = [(kk, (CC.TH1 - CC.TH0 + 360.0 * kk - sum(sweeps)) / gaps) for kk in range(0, 40)]
        cands = [c for c in cands if c[1] > 10.0]
        inside = [c for c in cands if lo <= c[1] <= hi]
        k, J = min(inside or cands, key=lambda c: abs(c[1] - mid))
    else:
        J = (CC.TH1 - CC.TH0 + 360.0 * k - sum(sweeps)) / gaps
    out, a = [], CC.TH0
    for s in sweeps:
        out.append(a)
        a += s + J
    return out, J


def make_beat_state(setups, n, d0, T0, h0, poi, bpm, accents=(), az0s=None, k=None):
    """Beat-cut set-ups: [(frames, dict(look))]; look keys: d (x the standard distance), h, t (target), lens, roll,
    wmid (middle speed), snap (deg per beat snap) with snap_beats (beat numbers inside the set-up, 0 = its first
    frame), snap_w (snap width, default 1.3: about 5 frames), attack (frames an accent takes to rise to its beat,
    default 1), to (another look the set-up eases into by its last frame, so a set-up can open on one view and whip out
    on the standard one), dir (+1, or -1 to whip the other way round: ping-pong cuts). accents: [(beat number, kind,
    amount, decay frames)] with kind 'punch' (lens x (1 + amount)) or 'push' (distance x (1 - amount)).
    k: whole extra turns for the plan (None picks a forward jump of 20-100 deg; k=0 with ping-pong set-ups keeps the
    camera rocking round one side). Returns state(f) -> (pos, look, roll, lens) and info (cuts, spans, az0s, jump)."""
    total = sum(s[0] for s in setups)
    assert total == n, (total, n)
    bl = beat_len(bpm)
    spans, a = [], 1
    for nf, prm in setups:
        assert abs(((a - 1) / bl) - round((a - 1) / bl)) < 1e-6, ('set-up does not start on a beat', a, bpm)
        spans.append((a, a + nf - 1, nf, prm))
        a += nf
    wm = [prm.get('wmid') for _, _, _, prm in spans]
    dr = [prm.get('dir', 1) for _, _, _, prm in spans]
    snap_frames = [[a0 + b * bl for b in prm.get('snap_beats', [])] for a0, b0, nf, prm in spans]
    snap_tot = [prm.get('snap', 30.0) * len(snap_frames[i]) for i, (a0, b0, nf, prm) in enumerate(spans)]
    if az0s is None:
        az0s, J = plan_az0([s[2] for s in spans], wm, extra=snap_tot, dirs=dr, k=k)
    else:
        J = None
    acc = [(beat_frame(bpm, b), kind, amt, dec) for b, kind, amt, dec in accents]
    cuts = [s[0] for s in spans[1:]]

    def which(f):
        for i, (a0, b0, nf, prm) in enumerate(spans):
            if f <= b0:
                return i
        return len(spans) - 1

    def target(look):
        return tuple(CC.resolve(look['t'], poi)) if 't' in look else tuple(T0)

    def state(f):
        i = 0 if f < 1 else which(math.floor(f))
        a0, b0, nf, prm = spans[i]
        to = prm.get('to')
        w = 0.0
        if to is not None:
            u = min(1.0, max(0.0, (f - a0) / max(1.0, nf - 1.0)))
            w = u * u * (3.0 - 2.0 * u)

        def g(key, default):
            v = prm.get(key, default)
            return v if to is None else v + (to.get(key, default) - v) * w
        rel = setup_az(f, a0, nf, 0.0, wm[i])
        if snap_frames[i]:
            rel += snaps(f, snap_frames[i], prm.get('snap', 30.0), prm.get('snap_w', 1.3))
        az = az0s[i] + dr[i] * rel
        d = d0 * g('d', 1.0)
        lens = g('lens', 24.0)
        for fa, kind, amt, dec in acc:
            if a0 <= fa <= b0 + 0.5:
                p = pulse(f, fa, dec, attack=prm.get('attack', 1.0))
                if kind == 'punch':
                    lens = lens * (1.0 + amt * p)
                elif kind == 'push':
                    d = d * (1.0 - amt * p)
        p0 = prm.get('p', (0.0, 0.0))
        p1 = to.get('p', (0.0, 0.0)) if to is not None else p0
        px, py = p0[0] + (p1[0] - p0[0]) * w, p0[1] + (p1[1] - p0[1]) * w
        h = g('h', h0)
        t0 = target(prm)
        t1 = target(to) if to is not None else t0
        tg = tuple(t0[k] + (t1[k] - t0[k]) * w for k in range(3))
        a = math.radians(az)
        pos = (px + d * math.cos(a), py + d * math.sin(a), h)
        look = (tg[0] - pos[0], tg[1] - pos[1], tg[2] - pos[2])
        return pos, look, g('roll', 0.0), lens
    snapf = [fr for fl in snap_frames for fr in fl]
    return state, dict(cuts=cuts, spans=[(s[0], s[1]) for s in spans], az0s=az0s, jump=J, snaps=snapf, dirs=dr)


def beat_orbit_az(f, n, period, laps, a=0.7, a0=CC.TH0):
    """A continuous orbit whose whips peak on a beat grid: `laps` laps in n frames, the speed (1 + a) x average on every
    `period`-th frame from frame 1 and (1 - a) x halfway between; loops when n is a whole number of periods."""
    q = n / period
    p = (f - 1) / n
    return a0 + 360.0 * laps * p + (360.0 * laps / q) * a * math.sin(2 * math.pi * q * p) / (2 * math.pi)


def snap_orbit_az(f, n, period, laps, snap, width=1.3, a0=CC.TH0):
    """A continuous orbit that snaps round on a beat grid (round 14): a steady drift plus a smooth `snap`-deg step
    centred on every `period`-th frame from frame 1, `laps` laps in n frames; loops when n is a whole number of
    periods (the snaps either side of the loop are included, so frame n + 1 is frame 1 plus whole laps)."""
    q = int(round(n / float(period)))
    w = (360.0 * laps - q * snap) / float(n)
    assert w >= 0.0, ('snaps add up to more than the laps', laps, snap, q)
    ks = range(-3, q + 4)
    sig = lambda x: 1.0 / (1.0 + math.exp(-x))
    S = lambda g: sum(sig((g - 1 - k * period) / width) for k in ks)
    return a0 + w * (f - 1) + snap * (S(f) - S(1))


def markers(bpm, n):
    """Timeline markers (name, frame) for every beat in n frames: '1.1' is bar 1 beat 1."""
    bl = beat_len(bpm)
    out, k = [], 0
    while True:
        f = beat_frame(bpm, k)
        if f > n + 1e-6:
            break
        out.append((f'{k // 4 + 1}.{k % 4 + 1}', int(round(f))))
        k += 1
    return out
