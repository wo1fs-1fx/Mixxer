"""Precompute the paths the Sim Lab effects follow (viz/effects_sim.py), into src/mixxer/assets/sim_paths.npz.

    python3 build/make_simpaths.py

Strange attractors (the Sim Lab's GN5-GN7, GN17-GN20, with its parameters) integrated with RK4 past their transient,
resampled to even arc length, centred and scaled to fit a unit sphere, with a normal per point that turns as little
as it can along the path (a rotation-minimising frame: a waveform riding it never flips); and 24 double
pendulums (GN16: equal masses, 0.5 m arms, let go at 2.45 rad, a ten-thousandth of a radian apart) integrated with
RK4 for 60 s, the lower bob stored 120 times a second. Pure numpy; Mixxer only reads the result (simpaths.py), so
nothing runs while a song plays or renders.
"""
import os

import numpy as np

M = 16384                     # samples along each attractor
PEND, HZ, SECS = 24, 120, 60  # double pendulums: how many, samples a second, how long


def lorenz(p):
    x, y, z = p
    return np.array([10.0 * (y - x), x * (28.0 - z) - y, x * y - 8.0 / 3.0 * z])


def aizawa(p, a=0.95, b=0.7, c=0.6, d=3.5, e=0.25, f=0.1):
    x, y, z = p
    return np.array([(z - b) * x - d * y, d * x + (z - b) * y,
                     c + a * z - z ** 3 / 3.0 - (x * x + y * y) * (1.0 + e * z) + f * z * x ** 3])


def thomas(p, b=0.19):
    x, y, z = p
    return np.array([np.sin(y) - b * x, np.sin(z) - b * y, np.sin(x) - b * z])


def halvorsen(p, a=1.89):
    x, y, z = p
    return np.array([-a * x - 4 * y - 4 * z - y * y, -a * y - 4 * z - 4 * x - z * z, -a * z - 4 * x - 4 * y - x * x])


def rossler(p, a=0.2, b=0.2, c=5.7):
    x, y, z = p
    return np.array([-y - z, x + a * y, b + z * (x - c)])


def dadras(p):
    x, y, z = p
    return np.array([y - 3.0 * x + 2.7 * y * z, 1.7 * y - x * z + z, 2.0 * x * y - 9.0 * z])


def sprott(p):
    x, y, z = p
    return np.array([y + 2.07 * x * y + x * z, 1.0 - 1.79 * x * x + y * z, x - x * x - y * y])


# name: (field, start, dt, transient steps, steps between samples before resampling)
ATTRACTORS = {
    'lorenz': (lorenz, (0.1, 0.0, 20.0), 0.002, 4000, 2),
    'aizawa': (aizawa, (0.1, 0.0, 0.0), 0.005, 8000, 2),
    'thomas': (thomas, (0.1, 0.0, 0.0), 0.04, 6000, 2),
    'halvorsen': (halvorsen, (-1.48, -1.51, 2.04), 0.003, 6000, 2),
    'rossler': (rossler, (0.1, 0.0, 0.0), 0.01, 8000, 2),
    'dadras': (dadras, (1.1, 2.1, -2.0), 0.003, 8000, 2),
    'sprott': (sprott, (0.63, 0.47, -0.54), 0.006, 8000, 2),
}


def rk4(f, p, dt):
    k1 = f(p)
    k2 = f(p + 0.5 * dt * k1)
    k3 = f(p + 0.5 * dt * k2)
    k4 = f(p + dt * k3)
    return p + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def attractor(name):
    f, p0, dt, skip, stride = ATTRACTORS[name]
    p = np.array(p0, dtype=np.float64)
    for _ in range(skip):
        p = rk4(f, p, dt)
    n_raw = M * 3                  # oversample, then resample to even arc length
    out = np.empty((n_raw, 3))
    for i in range(n_raw):
        for _ in range(stride):
            p = rk4(f, p, dt)
        out[i] = p
    seg = np.linalg.norm(np.diff(out, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], M)
    pts = np.stack([np.interp(t, s, out[:, k]) for k in range(3)], axis=1)
    c = pts.mean(axis=0)
    pts -= c
    r = float(np.percentile(np.linalg.norm(pts, axis=1), 99.5))
    pts /= max(r, 1e-9)
    tan = np.gradient(pts, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    return pts.astype(np.float32), rmf_normals(pts, tan).astype(np.float32)


def rmf_normals(pts, tan):
    """A normal that turns as little as it can along the path (a rotation-minimising frame, by double reflection:
    Wang et al. 2008), so a waveform riding it never flips: it starts as up as it can be."""
    n = np.empty_like(pts)
    up = np.array([0.0, 0.0, 1.0])
    r = up - np.dot(up, tan[0]) * tan[0]
    if np.linalg.norm(r) < 1e-6:
        r = np.array([0.0, 1.0, 0.0]) - tan[0, 1] * tan[0]
    r /= np.linalg.norm(r)
    n[0] = r
    for i in range(len(pts) - 1):
        v1 = pts[i + 1] - pts[i]
        c1 = float(np.dot(v1, v1))
        if c1 < 1e-20:
            n[i + 1] = r
            continue
        rl = r - (2.0 / c1) * np.dot(v1, r) * v1
        tl = tan[i] - (2.0 / c1) * np.dot(v1, tan[i]) * v1
        v2 = tan[i + 1] - tl
        c2 = float(np.dot(v2, v2))
        r = rl - (2.0 / c2) * np.dot(v2, rl) * v2 if c2 > 1e-20 else rl
        r = r - np.dot(r, tan[i + 1]) * tan[i + 1]          # (keep it exactly across the path)
        r /= max(np.linalg.norm(r), 1e-12)
        n[i + 1] = r
    return n


def pendulums():
    """24 double pendulums; returns (PEND, HZ*SECS, 3): the lower bob in the x-z plane, arms adding up to 1."""
    g, L1, L2, m1, m2 = 9.81, 0.5, 0.5, 1.0, 1.0
    th = 2.45 + np.arange(PEND) * 1e-4
    s = np.stack([th, np.zeros(PEND), th, np.zeros(PEND)], axis=1)       # th1, w1, th2, w2

    def f(s):
        t1, w1, t2, w2 = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
        d = t1 - t2
        den = 2 * m1 + m2 - m2 * np.cos(2 * t1 - 2 * t2)
        a1 = (-g * (2 * m1 + m2) * np.sin(t1) - m2 * g * np.sin(t1 - 2 * t2)
              - 2 * np.sin(d) * m2 * (w2 * w2 * L2 + w1 * w1 * L1 * np.cos(d))) / (L1 * den)
        a2 = (2 * np.sin(d) * (w1 * w1 * L1 * (m1 + m2) + g * (m1 + m2) * np.cos(t1)
                               + w2 * w2 * L2 * m2 * np.cos(d))) / (L2 * den)
        return np.stack([w1, a1, w2, a2], axis=1)
    sub = 10
    dt = 1.0 / (HZ * sub)
    n = HZ * SECS
    out = np.empty((PEND, n, 3), np.float32)
    for i in range(n):
        x = L1 * np.sin(s[:, 0]) + L2 * np.sin(s[:, 2])
        z = -L1 * np.cos(s[:, 0]) - L2 * np.cos(s[:, 2])
        out[:, i, 0], out[:, i, 1], out[:, i, 2] = x, 0.0, z
        for _ in range(sub):
            k1 = f(s)
            k2 = f(s + 0.5 * dt * k1)
            k3 = f(s + 0.5 * dt * k2)
            k4 = f(s + dt * k3)
            s = s + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
    return out


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = {}
    for name in ATTRACTORS:
        p, n = attractor(name)
        if name == 'rossler':          # its flat spiral band faces the camera (Mixxer looks along +Y)
            p, n = p[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0], np.float32), n[:, [0, 2, 1]] * \
                np.array([1.0, -1.0, 1.0], np.float32)
        data['p_' + name] = p
        data['n_' + name] = n
        print(name, p.shape, 'extent', np.round(p.min(axis=0), 2), np.round(p.max(axis=0), 2))
    pe = pendulums()
    data['pend'] = pe.reshape(-1, 3)
    spread = np.linalg.norm(pe - pe[:1], axis=2).max(axis=0)
    print('pendulums', pe.shape, 'spread at 2, 5, 10, 20, 40 s', [round(float(spread[int(t * HZ)]), 3)
                                                                   for t in (2, 5, 10, 20, 40)])
    out = os.path.join(root, 'src', 'mixxer', 'assets', 'sim_paths.npz')
    np.savez_compressed(out, **data)
    print('wrote', out, os.path.getsize(out) // 1024, 'KB')


if __name__ == '__main__':
    main()
