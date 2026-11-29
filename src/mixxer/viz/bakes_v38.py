"""v38: the stand-ins the round-11 changes need, made once when their Looks are built (nothing here runs while the
song plays or renders):

  MX Arm Hand   the hand of the Bad Normals kit's pixel-sort thumbnail (round 11 on Pixel Sort Hand: "can u use the
                same hand from the thumbnail and ensure it looks the same in terms of the pixel sorting"): a right
                hand and forearm, palm down, the index reaching out, the other fingers curling more and more, the
                thumb relaxed underneath - the pose of The Creation of Adam, about 1.2 m wrist to fingertip. Built
                from the kit's published measurements (its skeleton, radii, curls and the pose fitted to his frame:
                the user's own kit page, read, not run) as a distance field of round cones, ellipsoids and a rounded
                box joined by smooth minimums, meshed here by surface nets (numpy) and smoothed. It carries two
                attributes the pixel sort reads: mx_along (0 on the fingers .. 1 up the back of the hand: his streaks
                grow longer that way) and mx_bare (1 where he left the stone bare - the back of the hand over the
                thumb, the far forearm).

The objects are kept out of the scene (only the Looks that read them through Object Info show them).
"""
import math

import numpy as np

import bpy

HELPER_VERSION = 1

# the kit's measurements (hand space: the wrist at the origin, the fingers toward -x, the thumb side -y, the back +z)
_FINGERS = {     # MCP joint, splay (deg, + toward the little finger), the three bones' lengths, radii MCP/PIP/DIP/tip
    'index': ((-0.62, -0.185, 0.0), -5.0, (0.25, 0.15, 0.115), (0.066, 0.058, 0.052, 0.046)),
    'middle': ((-0.65, -0.055, 0.005), 0.0, (0.275, 0.17, 0.12), (0.068, 0.060, 0.053, 0.047)),
    'ring': ((-0.62, 0.075, 0.0), 5.0, (0.255, 0.16, 0.115), (0.063, 0.056, 0.050, 0.044)),
    'pinky': ((-0.555, 0.19, -0.015), 10.0, (0.195, 0.12, 0.10), (0.055, 0.049, 0.044, 0.040)),
}
_CURL = {'index': (-12.9, 9.0, 7.0), 'middle': (19.4, 36.9, 22.1), 'ring': (30.8, 55.4, 27.7),
         'pinky': (32.7, 55.6, 25.0)}                     # flexion at each joint (deg)
_THUMB_ROOT = (-0.09, -0.12, -0.045)
_THUMB = (((-0.666, -0.700, -0.259), 0.27, 0.096, 0.086),     # (direction, length, radius in, radius out)
          ((-0.867, -0.487, -0.113), 0.20, 0.086, 0.076),
          ((-0.952, -0.300, -0.017), 0.15, 0.076, 0.067))
_POSE = (26.72, 0.78, -4.58, (0.574, -0.404, -0.146))         # pitch, yaw, roll (deg), offset: his frame from
_CAMERA = (0.0, -3.6, 0.0)                                    # (0, -3.6, 0), 50 mm, looking along +y
_FOREARM = 1.45


def _keep(ob):
    ob['mixxer'] = 1
    ob['mx_helper'] = HELPER_VERSION
    ob.use_fake_user = True
    return ob


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _bones():
    """The fingers' and thumb's bones as (start, end, radius at start, radius at end) chains."""
    chains = {}
    down = np.array((0.0, 0.0, -1.0))
    for name, (mcp, splay, lens, radii) in _FINGERS.items():
        s = math.radians(splay)
        d0 = np.array((-math.cos(s), math.sin(s), 0.0))
        p, bend, segs = np.array(mcp, float), 0.0, []
        for i, L in enumerate(lens):
            bend += math.radians(_CURL[name][i])
            d = _unit(math.cos(bend) * d0 + math.sin(bend) * down)
            q = p + d * L
            segs.append((p, q, radii[i], radii[i + 1]))
            p = q
        chains[name] = segs
    p, segs = np.array(_THUMB_ROOT, float), []
    for d, L, r0, r1 in _THUMB:
        q = p + _unit(d) * L
        segs.append((p, q, r0, r1))
        p = q
    chains['thumb'] = segs
    return chains


def _cone(p, a, b, r0, r1):
    """Distance to a capsule whose radius runs from r0 at a to r1 at b (p: (n, 3))."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / float(ab @ ab), 0.0, 1.0)
    off = p - a - t[:, None] * ab
    return np.sqrt((off * off).sum(1)) - (r0 + (r1 - r0) * t)


def _ellipsoid(p, c, r):
    r = np.asarray(r, float)
    q = (p - np.asarray(c, float)) / r
    k0 = np.sqrt((q * q).sum(1))
    q2 = q / r
    k1 = np.sqrt((q2 * q2).sum(1)) + 1e-9
    return k0 * (k0 - 1.0) / k1


def _rbox(p, c, half, rad):
    q = np.abs(p - np.asarray(c, float)) - np.asarray(half, float)
    out = np.sqrt((np.maximum(q, 0.0) ** 2).sum(1))
    return out + np.minimum(q.max(1), 0.0) - rad


def _smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def _field(p, chains):
    """The hand's signed distance (negative inside) at p (n, 3), hand space."""
    palm = _rbox(p, (-0.34, 0.0, 0.004), (0.25, 0.19, 0.045), 0.055)
    for name in ('index', 'middle', 'ring', 'pinky'):
        mcp = chains[name][0][0]
        palm = _smin(palm, _cone(p, (-0.10, mcp[1] * 0.55, 0.05), mcp + np.array((0.0, 0.0, 0.012)), 0.08, 0.075),
                     0.05)
    palm = _smin(palm, _ellipsoid(p, (-0.22, -0.14, -0.055), (0.20, 0.10, 0.085)), 0.06)    # the thumb's pad
    palm = _smin(palm, _ellipsoid(p, (-0.30, 0.165, -0.04), (0.22, 0.075, 0.07)), 0.05)     # the little finger's
    arm = _cone(p * np.array((1.0, 1.0 / 1.32, 1.0 / 0.84)), (0.02, 0.0, 0.01), (_FOREARM, 0.0, 0.06), 0.17, 0.235)
    d = _smin(palm, arm, 0.09)
    for name, segs in chains.items():
        f = None
        for a, b, r0, r1 in segs:
            s = _cone(p, a, b, r0, r1)
            f = s if f is None else _smin(f, s, 0.014)
        d = _smin(d, f, 0.06 if name == 'thumb' else 0.035)
    return d


def _nets(f, lo, h):
    """Surface nets on the grid f (inside < 0): a vertex in every cell the surface crosses (the mean of where it
    crosses the cell's edges), a quad across every grid edge it crosses (the four cells round that edge), turned so
    it faces out. -> (verts (n, 3), quads (m, 4))."""
    shp = np.array(f.shape)
    cdim = shp - 1
    ncell = int(np.prod(cdim))
    acc = np.zeros((ncell, 3))
    cnt = np.zeros(ncell)
    inside = f < 0.0
    quads = []
    cid_of = None

    def cid(i, j, k):
        return (i * cdim[1] + j) * cdim[2] + k
    cid_of = cid
    for ax in range(3):
        a0 = [slice(None)] * 3
        a1 = [slice(None)] * 3
        a0[ax], a1[ax] = slice(0, -1), slice(1, None)
        s0, s1 = inside[tuple(a0)], inside[tuple(a1)]
        hit = np.nonzero(s0 != s1)
        f0, f1 = f[tuple(a0)][hit], f[tuple(a1)][hit]
        t = f0 / (f0 - f1)
        pt = np.stack([c.astype(float) for c in hit], 1)
        pt[:, ax] += t
        b, c = (ax + 1) % 3, (ax + 2) % 3
        # the four cells round each crossed edge: its index along ax, and one less or not along the other two
        for db in (0, 1):
            for dc in (0, 1):
                idx = [hit[0].copy(), hit[1].copy(), hit[2].copy()]
                idx[b] -= db
                idx[c] -= dc
                ok = (idx[b] >= 0) & (idx[b] < cdim[b]) & (idx[c] >= 0) & (idx[c] < cdim[c]) & (idx[ax] < cdim[ax])
                lin = cid_of(idx[0][ok], idx[1][ok], idx[2][ok])
                for q in range(3):
                    acc[:, q] += np.bincount(lin, weights=pt[ok, q], minlength=ncell)
                cnt += np.bincount(lin, minlength=ncell)
        # the quad across each crossed edge, when all four cells round it are in the grid
        ok = (hit[b] >= 1) & (hit[b] < cdim[b] + 0) & (hit[c] >= 1) & (hit[c] < cdim[c] + 0)
        ok &= hit[ax] < cdim[ax]
        ii = [hh[ok] for hh in hit]
        lower_in = s0[hit][ok]
        corners = []
        for db, dc in ((1, 1), (0, 1), (0, 0), (1, 0)):
            idx = [ii[0].copy(), ii[1].copy(), ii[2].copy()]
            idx[b] -= db
            idx[c] -= dc
            corners.append(cid_of(idx[0], idx[1], idx[2]))
        qd = np.stack(corners, 1)
        qd[~lower_in] = qd[~lower_in][:, ::-1]
        quads.append(qd)
    used = cnt > 0
    vid = -np.ones(ncell, np.int64)
    vid[used] = np.arange(int(used.sum()))
    verts = np.asarray(lo, float) + (acc[used] / cnt[used, None]) * h
    q = vid[np.concatenate(quads, 0)]
    q = q[(q >= 0).all(1)]
    return verts, q


def _taubin(verts, quads, rounds=2, lam=0.5, mu=-0.53):
    """Smoothing that keeps the volume: a step toward the neighbours' mean, a step back, `rounds` times."""
    e = np.concatenate([quads[:, [0, 1]], quads[:, [1, 2]], quads[:, [2, 3]], quads[:, [3, 0]]], 0)
    e = np.concatenate([e, e[:, ::-1]], 0)
    n = len(verts)
    deg = np.maximum(np.bincount(e[:, 0], minlength=n), 1).astype(float)
    v = verts.copy()
    for _ in range(rounds):
        for w in (lam, mu):
            m = np.stack([np.bincount(e[:, 0], weights=v[e[:, 1], q], minlength=n) for q in range(3)], 1) / deg[:, None]
            v = v + w * (m - v)
    return v


def _pose(v):
    pitch, yaw, roll, off = _POSE
    p, y, r = math.radians(pitch), math.radians(yaw), math.radians(roll)
    rx = np.array(((1, 0, 0), (0, math.cos(r), -math.sin(r)), (0, math.sin(r), math.cos(r))))
    ry = np.array(((math.cos(p), 0, math.sin(p)), (0, 1, 0), (-math.sin(p), 0, math.cos(p))))
    rz = np.array(((math.cos(y), -math.sin(y), 0), (math.sin(y), math.cos(y), 0), (0, 0, 1)))
    return v @ (rz @ ry @ rx).T + np.asarray(off, float)


def arm_hand_arrays(h=0.009):
    """-> verts (his frame's world, the kit camera at (0, -3.6, 0)), quads, mx_along, mx_bare. numpy only."""
    chains = _bones()
    lo = np.array((-1.4, -0.62, -0.7))               # (room round the thumb's tip and the forearm's end)
    hi = np.array((_FOREARM + 0.35, 0.42, 0.34))
    n = np.ceil((hi - lo) / h).astype(int) + 1
    xs, ys, zs = (lo[i] + h * np.arange(n[i]) for i in range(3))
    f = np.empty(tuple(n), np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing='ij')
    sl = np.stack([np.zeros(yy.size), yy.ravel(), zz.ravel()], 1)
    for i, x in enumerate(xs):                      # (a slab at a time keeps the memory down)
        sl[:, 0] = x
        f[i] = _field(sl, chains).reshape(n[1], n[2])
    v, q = _nets(f, lo, h)
    v = _taubin(v, q, 2)
    t = np.clip((v[:, 0] + 0.3) / 1.1, 0.0, 1.0)
    along = t * t * (3.0 - 2.0 * t)                # (his: 0.07 m on the fingers .. 0.26 m on the back of the hand)
    w = _pose(v)
    cx, cy, cz = _CAMERA
    d = np.maximum(w[:, 1] - cy, 1e-3)
    u = 0.5 + 50.0 * (w[:, 0] - cx) / (36.0 * d)
    vv = 0.5 - 50.0 * (w[:, 2] - cz) / (20.25 * d)
    bare = (((u > 0.46) & (u < 0.62) & (vv < 0.42)) | (w[:, 0] > 1.2)).astype(float)
    return w, q, along, bare


def arm_hand():
    """-> the MX Arm Hand object (made once): the kit thumbnail's hand, in his frame's place (the kit camera at
    (0, -3.6, 0) looking along +y frames it as his thumbnail does). Its bounds' centre and longest side are kept on
    it (mx_center, mx_size) for the Look that fits it."""
    ob = bpy.data.objects.get('MX Arm Hand')
    if ob is not None and ob.type == 'MESH' and int(ob.get('mx_helper', 0)) == HELPER_VERSION:
        return ob
    v, q, along, bare = arm_hand_arrays()
    me = bpy.data.meshes.new('MX Arm Hand')
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    me.loops.add(q.size)
    me.loops.foreach_set('vertex_index', q.astype(np.int32).ravel())
    me.polygons.add(len(q))
    me.polygons.foreach_set('loop_start', (np.arange(len(q)) * 4).astype(np.int32))
    me.update(calc_edges=True)
    for name, vals in (('mx_along', along), ('mx_bare', bare)):
        a = me.attributes.new(name, 'FLOAT', 'POINT')
        a.data.foreach_set('value', vals.astype(np.float32))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.validate()
    if ob is None:
        ob = bpy.data.objects.new('MX Arm Hand', me)
    else:
        ob.data = me
    lo, hi = v.min(0), v.max(0)
    ob['mx_center'] = [float(x) for x in (lo + hi) / 2.0]
    ob['mx_size'] = float((hi - lo).max())
    return _keep(ob)
