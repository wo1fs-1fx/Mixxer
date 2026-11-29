"""
cutcore.py - pure-Python camera states for the cut shots (no bpy, so the same code runs in Blender and in checks).

Every cut shot starts and ends on O2b-4's whip: an orbit round the machine, the same way round, at 7x O2b-4's average
speed on the first and last frame (14.2 deg/frame), decaying with a 4.35-frame time constant, 1 m up (lower on small
machines), 24 mm, framed as O2b-4. The first frame is at -90 deg and the last at +90 deg (plus whole turns), so the end
of any shot cuts into the start of any other exactly the way O2b-4 cuts into itself. What happens between frame 14 and
frame n-13 is the shot's own: tracks of keys in middle time m (0 at frame 14, 1 at frame n-13) for the extra azimuth,
distance, height, target, orbit centre, lens and roll, interpolated with monotone cubics that are flat at both ends.
"""
import math

# O2b-4's five-key Inverse S, in absolute frames (exact for 90 frames, the same whips for any length)
E_X, M_X, N0, SWEEP0 = 7.0, 0.35, 89, 180.0
TAU = (1 - M_X) / (2 * (E_X - M_X))                  # 0.04887 of the 89-frame shot
TAUF = TAU * N0                                       # 4.35 frames
AW = SWEEP0 * (E_X - M_X) * TAU                       # 58.5 deg in each whip beyond the drift
WM = SWEEP0 * M_X / N0                                # 0.708 deg/frame drift
WE = WM + AW / TAUF                                   # 14.16 deg/frame on the first and last frame
TH0, TH1 = -90.0, 90.0
EDGE = 13                                             # frames of pure whip at each end


def handle_az(f, n, th0=TH0):
    return th0 + WM * (f - 1) + AW * ((1 - math.exp(-(f - 1) / TAUF)) + (math.exp(-(n - f) / TAUF) - math.exp(-(n - 1) / TAUF)))


def handle_sweep(n):
    return WM * (n - 1) + 2 * AW * (1 - math.exp(-(n - 1) / TAUF))


def handle_az2(f, n, wmid, th0=TH0):
    """The same whips (14.2 deg/frame on the first and last frame, 4.35-frame decay) settling onto a steady middle speed
    wmid instead of O2b-4's 0.71 deg/frame drift, so the middle keeps moving."""
    A = (WE - wmid) * TAUF
    return th0 + wmid * (f - 1) + A * ((1 - math.exp(-(f - 1) / TAUF)) + (math.exp(-(n - f) / TAUF) - math.exp(-(n - 1) / TAUF)))


def wmid_for(n, sweep):
    """Steady middle speed that makes the whole shot sweep `sweep` deg with the standard whips at both ends."""
    c = 2 * TAUF * (1 - math.exp(-(n - 1) / TAUF))
    return (sweep - WE * c) / ((n - 1) - c)


def g_end_options(n):
    """Extra azimuth the middle must add so the last frame lands on +90 (mod 360)."""
    base = TH0 + handle_sweep(n)
    return [TH1 + 360 * k - base for k in range(-1, 3)]


def pchip(xs, ys):
    """Monotone cubic through (xs, ys); flat where the data turns."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    dl = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    d = [0.0] * n
    for i in range(1, n - 1):
        if dl[i - 1] * dl[i] <= 0:
            d[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            d[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    d[0], d[-1] = 0.0, 0.0

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = 0
        while xs[i + 1] < x:
            i += 1
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * d[i] + (-2 * t3 + 3 * t2) * ys[i + 1]
                + (t3 - t2) * h[i] * d[i + 1])
    return f


def track(keys, base, end=None):
    """keys [(m, value)] in middle time; value may be a number or a tuple. Flat at base before m=0 and at end after m=1."""
    end = base if end is None else end
    vec = isinstance(base, (tuple, list))
    pts = [(-0.25, base), (0.0, base)] + sorted(keys, key=lambda k: k[0]) + [(1.0, end), (1.25, end)]
    xs = [p[0] for p in pts]
    if not vec:
        return pchip(xs, [float(p[1]) for p in pts])
    fs = [pchip(xs, [float(p[1][i]) for p in pts]) for i in range(len(base))]
    return lambda x: tuple(g(x) for g in fs)


def resolve(v, poi):
    """A target given as a poi name, (name, (dx, dy, dz)) or a plain (x, y, z)."""
    if isinstance(v, str):
        return tuple(poi[v]['center'])
    if isinstance(v, (tuple, list)) and len(v) == 2 and isinstance(v[0], str):
        c = poi[v[0]]['center']
        return tuple(c[i] + v[1][i] for i in range(3))
    return tuple(v)


def base_frame(height):
    """Target and camera height of the standard whip for a machine of this height."""
    tz = min(1.0, 0.45 * height)
    return (0.0, 0.0, tz), tz


def make_state(spec, n, d0, T0, h0, poi):
    """spec: dict of tracks in middle time. Returns state(f) -> (pos, look, roll, lens) and info.
    Steady middles (round 12): 'wmid' deg/frame (the end lands wherever it lands), 'loop' k (seamless loop: the last
    frame steps into frame 1 at whip speed, k turns), or 'steady' with 'turns' (ends on +90 like O2b-4). 'edge' sets
    how many frames of pure whip there are at each end before the middle tracks start (13 by default)."""
    edge = spec.get('edge', EDGE)
    fa, fb = 1 + edge, n - edge
    steady = any(k in spec for k in ('wmid', 'loop', 'steady'))
    if steady:
        if 'loop' in spec:
            wmid = wmid_for(n, 360.0 * spec['loop'] - WE)
        elif 'wmid' in spec:
            wmid = float(spec['wmid'])
        else:
            wmid = wmid_for(n, TH1 - TH0 + 360.0 * spec.get('turns', 0))
        base_az = lambda f: handle_az2(f, n, wmid)
        target_end = 0.0
    else:
        wmid = WM
        base_az = lambda f: handle_az(f, n)
        opts = g_end_options(n)
        target_end = min(opts, key=lambda x: abs(x - 360 * spec.get('turns', 0)))
    gk = [(m, v) for m, v in spec.get('az', [])]
    ak = sorted(spec.get('azabs', []))                # absolute azimuth keys -> extra azimuth over the handle, sampled
    if ak:                                            # densely so holds stay holds (no creep back)
        A = pchip([k[0] for k in ak], [float(k[1]) for k in ak])
        m0, m1 = ak[0][0], ak[-1][0]
        steps = max(1, int(round((m1 - m0) / 0.02)))
        for i in range(steps + 1):
            m = m0 + (m1 - m0) * i / steps
            gk.append((m, A(m) - base_az(fa + m * (fb - fa))))
    if steady and ak and 'wmid' in spec:              # free end: the last absolute key's offset carries on to the end
        target_end = gk[-1][1]
    G = track(gk, 0.0, target_end)
    D = track(spec.get('d', []), 1.0, spec.get('d_end'))     # *_end: a whip out that ends somewhere else (higher, wider)
    H = track(spec.get('h', []), h0, spec.get('h_end'))
    T = track([(m, resolve(v, poi)) for m, v in spec.get('t', [])], tuple(T0), resolve(spec['t_end'], poi) if 't_end' in spec else None)
    P = track(spec.get('p', []), (0.0, 0.0), spec.get('p_end'))
    L = track(spec.get('lens', []), 24.0, spec.get('lens_end'))
    R = track(spec.get('roll', []), 0.0, spec.get('roll_end', 0.0))

    def m_of(f):
        return (f - fa) / float(fb - fa)

    def state(f):
        m = m_of(f)
        az = math.radians(base_az(f) + G(m))
        d = d0 * D(m)
        px, py = P(m)
        pos = (px + d * math.cos(az), py + d * math.sin(az), H(m))
        tg = T(m)
        look = (tg[0] - pos[0], tg[1] - pos[1], tg[2] - pos[2])
        return pos, look, R(m), L(m)
    return state, dict(g_end=target_end, fa=fa, fb=fb, wmid=wmid, sweep=base_az(n) - base_az(1) + target_end)


def setup_sweep(nf):
    return handle_sweep(nf)


def make_setups_state(setups, n, d0, T0, h0, poi):
    """Whip-cut set-ups inside one shot: [(frames, dict(az0=?, d=, h=, t=, lens=, roll=, p=))]. The first set-up starts at
    -90 deg on the standard whip and the last ends at +90; every cut is whip into whip at the same speed, same way round."""
    total = sum(s[0] for s in setups)
    assert total == n, (total, n)
    spans, a = [], 1
    for nf, prm in setups:
        spans.append((a, a + nf - 1, nf, prm))
        a += nf
    th0s = []
    for i, (a0, b0, nf, prm) in enumerate(spans):
        if i == 0:
            th0s.append(TH0)
        elif i == len(spans) - 1:
            th0s.append(TH1 - setup_sweep(nf))
        else:
            th0s.append(prm.get('az0', 0.0))
    cuts = [s[0] for s in spans[1:]]

    def which(f):
        for i, (a0, b0, nf, prm) in enumerate(spans):
            if f <= b0:
                return i
        return len(spans) - 1

    def state(f):
        i = 0 if f < 1 else which(math.floor(f))       # f + 0.5 before a cut still belongs to the set-up it ends
        a0, b0, nf, prm = spans[i]
        az = math.radians(th0s[i] + WM * (f - a0) + AW * ((1 - math.exp(-(f - a0) / TAUF)) + (math.exp(-(b0 - f) / TAUF) - math.exp(-(nf - 1) / TAUF))))
        d = d0 * prm.get('d', 1.0)
        px, py = prm.get('p', (0.0, 0.0))
        h = prm.get('h', h0)
        tg = resolve(prm['t'], poi) if 't' in prm else tuple(T0)
        pos = (px + d * math.cos(az), py + d * math.sin(az), h)
        look = (tg[0] - pos[0], tg[1] - pos[1], tg[2] - pos[2])
        return pos, look, prm.get('roll', 0.0), prm.get('lens', 24.0)
    return state, dict(cuts=cuts, spans=[(s[0], s[1]) for s in spans])


# ----------------------------------------------------------------------------- checks (used outside Blender)
def fit_distance(corners, lens, az, height, target, fill=0.8, aspect=16 / 9):
    half_w = 18.0 / lens
    half_h = half_w / aspect
    a = math.radians(az)

    def ok(d):
        P = (d * math.cos(a), d * math.sin(a), height)
        fx, fy, fz = (target[0] - P[0], target[1] - P[1], target[2] - P[2])
        L = math.sqrt(fx * fx + fy * fy + fz * fz)
        fwd = (fx / L, fy / L, fz / L)
        rx, ry, rz = fwd[1] * 1 - fwd[2] * 0, fwd[2] * 0 - fwd[0] * 1, 0.0
        rl = math.sqrt(rx * rx + ry * ry) or 1.0
        right = (rx / rl, ry / rl, 0.0)
        up = (right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0])
        for c in corners:
            v = (c[0] - P[0], c[1] - P[1], c[2] - P[2])
            z = v[0] * fwd[0] + v[1] * fwd[1] + v[2] * fwd[2]
            if z <= 0.05:
                return False
            if abs((v[0] * right[0] + v[1] * right[1]) / z) > fill * half_w or abs((v[0] * up[0] + v[1] * up[1] + v[2] * up[2]) / z) > fill * half_h:
                return False
        return True
    lo, hi = 0.3, 400.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return hi
