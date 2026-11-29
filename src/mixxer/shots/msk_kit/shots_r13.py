"""
shots_r13.py - round 13 of Machine Shot Lab.

From your round-12 notes: the floor lights staying on while a big warehouse light turns on above (A18b), the A38 cut
loops with forward-landing cuts and no floor-level stutter, X8 smoothed, A38-15/16 and A50-5 to A50-8 again as
orthographic shots, A45-8's drone inspection as seamless loops, and two batches of 270-frame flat-to-deep dolly zooms
like X8. The cut shots and the music batches (M, on a 4/4 beat at 60, 120 and 240 bpm) are in shots_r13c.py.
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from .shotlab import K
from . import shots_r6 as R6
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11 as R11
from . import shots_r11b as R11B
from . import shots_r12 as R12

ROUND = 13
SHOTS = {}
TWO_PI = 2.0 * math.pi
sstep = R9.sstep
FPV_NAMES, LEAN, BANK = R9.FPV_NAMES, R11.LEAN, R9.BANK
ORTHO_NAMES, ORTHO_REC, ISO = R12.ORTHO_NAMES, R12.ORTHO_REC, R12.ISO


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='iteration', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# =============================================================================== A18b: a warehouse light, floor lights stay on
WARE_WHITE = (1.0, 0.98, 0.95)
WARE_E = 8000.0


def warehouse_light(M, name, x, y, f_on, h=7.2, energy=WARE_E, spread=100.0, core=62.0, vis=0.55):
    """A warehouse high-bay light: a wide white spot high above, straight down, with a faint see-through core of light
    under it. It clunks on: a flash, a flicker, then a short warm-up to full."""
    L, c = R12.overhead_beam(M, name, x, y, h, core, energy, color=WARE_WHITE, vis=vis, blend=0.55, soft=0.45)
    L.data.spot_size = math.radians(spread)
    keys = [(1, 0.0), (f_on, 0.85), (f_on + 1, 0.2), (f_on + 2, 0.7), (f_on + 3, 0.45)]
    keys += [(f_on + 3 + i, 0.6 + 0.4 * sstep(0.0, 1.0, i / 10.0)) for i in range(1, 11)]
    R12.key_beam(L, c, keys, energy, WARE_WHITE, interp='CONSTANT')
    return L, c


WARE_REC = ('Warehouse light: a 100 deg white spot 7.2 m up, straight down, with a faint see-through core; it clunks on '
            '(a flash, a flicker, a 10-frame warm-up to full)')


@shot('A18b-19', 'Lights On, Ring, Warehouse Light', 'KX033', 'A18b-18', 'The floor ring comes on and stays on, then a big warehouse light clunks on high above the excavator.', batch='A18w')
def A18b_19(M):
    R12.ring_lamps(M)
    warehouse_light(M, 'L_Ware', 0.6, 0.6, 52)
    R11.ring_camera(M)
    return dict(what='The ring of floor lamps comes on round the excavator in turn and stays on, and at f52 a big warehouse light high above clunks on, the way a high-bay light does: a flash, a flicker, then it settles to full, lighting the excavator from above while the floor lamps keep glowing round it.',
                recipe=['Twelve floor lamps on a 3.4 m circle, on f6-f39, all stay on', WARE_REC + '; on at f52', 'Camera 1.3 m up orbits 30 -> 70 deg; 24 mm'])


@shot('A18b-20', 'Lights On, Glass Pillars, Warehouse Light', 'KX033', 'A18b-13', 'Your A18b-13 (the see-through pillars) with a warehouse light clunking on above once the pillars are up.', batch='A18w')
def A18b_20(M):
    for i, (x, y) in enumerate(R12.ring_lamps(M)):
        R12.light_pillar2(M, f'L_Pillar{i}', x, y, 46, h=2.8, energy=55.0, glow=5.0)
    warehouse_light(M, 'L_Ware', 0.6, 0.6, 62, energy=7000.0)
    R11.ring_camera(M)
    return dict(what='A18b-13 as you kept it, the floor ring lighting up and the see-through pillars shooting up at f46, and then at f62 a warehouse light high above clunks on and settles, so the excavator ends up lit from above and from the glowing pillars round it. Nothing turns off.',
                recipe=['Twelve floor lamps f6-f39; see-through pillars up at f46-f53', WARE_REC + '; on at f62', 'Camera orbits 30 -> 70 deg, 1.3 m up; 24 mm'])


@shot('A18b-21', 'Lights On, Warehouse Row', 'KX033', 'A18b-18', 'The floor ring stays on and three warehouse lights clunk on overhead one after another, the last right above the excavator.', batch='A18w')
def A18b_21(M):
    R12.ring_lamps(M)
    for i, (x, y, f_on) in enumerate([(-4.5, -5.5, 46), (4.5, -5.5, 54), (0.4, 0.4, 62)]):
        warehouse_light(M, f'L_Ware{i}', x, y, f_on, energy=WARE_E if i == 2 else 6000.0)
    R11.ring_camera(M)
    return dict(what='The floor ring comes on and stays on, then three warehouse lights clunk on overhead one after another, eight frames apart, like the lights of a warehouse coming on down the row: two over the floor beyond the excavator, then the last right above it.',
                recipe=['Twelve floor lamps f6-f39, all stay on', 'Three 100 deg white high-bay lights 7.2 m up, on at f46 and f54 (9 m apart, 5.5 m beyond the excavator) and f62 (right above it), each with the clunk-on flicker', 'Camera orbits 30 -> 70 deg; 24 mm'])


# =============================================================================== A38: cuts that land forward, no floor stutter
def forward_setups(rows, n, first_az, turns=1):
    """Set-ups for R12.whip_cuts2 from rows (sweep, (el0, el1), (d0, d1), (tx, tz), lens, (bank whip, bank mid), dutch):
    each starts a fixed amount forward round the orbit from where the last one ended (clockwise, as the A38 loops), so
    no cut lands back on an angle it has just shown, and the loop point does the same."""
    k = len(rows)
    total = sum(r[0] for r in rows)
    jump = (360.0 * turns - total) / k
    assert jump > 15.0, jump
    L = n // k
    out, a = [], first_az
    for i, (sw, el, dd, tt, ln, bk, dutch) in enumerate(rows):
        out.append((1 + L * i, L * (i + 1), (a, a - sw), el, dd, tt, ln, bk, dutch))
        a = a - sw - jump
    return out, jump


@shot('A38-17', 'Cut Loop, Three, Loader, Forward Cuts', 'SCL1000', 'A38-13', 'A38-13 with every cut landing 30 deg further on round the loader, and the floor-level set-up lifted off the floor.', mb_pos='START', batch='A38f')
def A38_17(M):
    rows = [(90, (10, 10), (5.0, 5.0), (0.1, 0.55), 22, (12, 3), 0.0),
            (90, (50, 24), (6.2, 4.6), (0.4, 0.5), 18, (10, 2), 0.0),
            (90, (14, 22), (3.9, 4.3), (0.3, 0.5), 18, (10, 3), 0.0)]
    setups, jump = forward_setups(rows, 90, 150.0)
    R12.whip_cuts2(M, setups, 90)
    return dict(what='What made those cuts choppy: two of the cuts landed back on angles the camera had just shown (each new set-up started 10-20 deg behind where the last one ended), and the floor-level set-up whipped 0.7 m off the floor, where the floor grid strobes past. Now every cut, the loop point included, lands 30 deg further on round the loader, so each one moves the story forward, and the low set-up starts at 14 deg and lifts to 22 deg as it sweeps.',
                recipe=[f'Three set-ups of 30 frames, each 90 deg, every cut {jump:.0f} deg forward round the loader', 'Low set-up: 14 -> 22 deg up, 3.9 -> 4.3 m, 18 mm (A38-13: 4 deg, 16 mm)', 'Inverse S 2.6x / 0.45x; Shutter Position Start; loops'],
                _names=FPV_NAMES)


@shot('A38-18', 'Cut Loop, Three, Loader, Harder Whips', 'SCL1000', 'A38-13', 'The forward-landing cuts with harder whips: the camera moves faster through every cut and glides slower in between.', mb_pos='START', batch='A38f')
def A38_18(M):
    rows = [(90, (10, 14), (5.0, 4.6), (0.1, 0.55), 22, (12, 3), 0.0),
            (90, (48, 26), (6.2, 4.6), (0.4, 0.5), 18, (10, 2), 0.0),
            (90, (26, 16), (4.4, 3.9), (0.3, 0.5), 18, (8, 2), 0.0)]
    setups, jump = forward_setups(rows, 90, 150.0)
    R12.whip_cuts2(M, setups, 90, E=3.4, m=0.4)
    return dict(what='The same forward-landing cuts with the motion changed too: each set-up whips at 3.4x the average speed into and out of every cut (A38-13: 2.6x) and glides at 0.4x through its middle, so the cut is carried by a harder whip, and the low set-up now dives from 26 to 16 deg instead of skimming the floor.',
                recipe=[f'Three set-ups of 30 frames, every cut {jump:.0f} deg forward', 'Inverse S 3.4x / 0.4x', 'Low set-up dives 26 -> 16 deg; Shutter Position Start; loops'],
                _names=FPV_NAMES)


A38_SIX = [(100, (12, 12), (5.0, 5.0), (0.1, 0.55), 22, (14, 3), 0.0),
           (80, (55, 26), (7.0, 4.4), (0.4, 0.5), 18, (10, 2), 0.0),
           (100, (12, 20), (3.8, 4.2), (0.3, 0.45), 18, (10, 3), 0.0),
           (90, (24, 14), (5.4, 4.6), (-0.4, 0.6), 24, (14, 3), 0.0),
           (95, (10, 18), (4.0, 4.2), (0.5, 0.4), 18, (10, 3), 0.0),
           (90, (34, 20), (6.0, 5.0), (0.0, 0.55), 22, (14, 3), 0.0)]


@shot('A38-19', 'Cut Loop, Six, Loader, Forward Cuts', 'SCL1000', 'A38-14', 'A38-14 with every cut landing forward round the loader and the two floor-level set-ups lifted.', mb_pos='START', frames=180, batch='A38f')
def A38_19(M):
    setups, jump = forward_setups(A38_SIX, 180, 170.0, turns=2)
    R12.whip_cuts2(M, setups, 180)
    return dict(what='A38-14 around f61-f91 cut from a high set-up to the floor-level one only 10 deg further round, and then back to a high one 10 deg behind it, so the two cuts read as stutters rather than cuts. Now all six set-ups keep their heights and lenses, every cut lands about 28 deg further round, and the two floor-level set-ups start at 10-12 deg and lift as they sweep.',
                recipe=[f'Six set-ups of 30 frames, two turns in all, every cut {jump:.0f} deg forward', 'The low set-ups at 12 -> 20 and 10 -> 18 deg on 18 mm (A38-14: 3-4 deg on 16 mm)', 'Inverse S 2.6x / 0.45x; Shutter Position Start; 180 frames, loops'],
                _names=FPV_NAMES)


@shot('A38-20', 'Cut Loop, Six, Loader, Harder Whips', 'SCL1000', 'A38-14', 'The six forward-landing set-ups on harder whips.', mb_pos='START', frames=180, batch='A38f')
def A38_20(M):
    setups, jump = forward_setups(A38_SIX, 180, 170.0, turns=2)
    R12.whip_cuts2(M, setups, 180, E=3.4, m=0.4)
    return dict(what='A38-19 with the motion changed as well: 3.4x the average speed through every cut and 0.4x through the middles, so each cut rides a harder whip.',
                recipe=[f'Six set-ups of 30 frames, every cut {jump:.0f} deg forward', 'Inverse S 3.4x / 0.4x', 'Shutter Position Start; 180 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== X8 and the 270-frame flat-to-deep zooms
def ease_go(t, floor=0.45):
    """0 -> 1 with the speed `floor` x average at both ends and the rest in a smooth hump: never stops, no jolt."""
    return (floor * t + (1.0 - math.cos(math.pi * t)) / math.pi * (1.0 - floor) * math.pi / 2.0) / (floor + (1.0 - floor))


def gauss_log(vals, sigma, closed=False):
    """Gaussian-smoothed values in log space (for distances), periodic if closed."""
    n = len(vals)
    lv = [math.log(v) for v in vals]
    r = int(3 * sigma) + 1
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    out = []
    for i in range(n):
        s = ws = 0.0
        for j, k in enumerate(range(-r, r + 1)):
            m = i + k
            if closed:
                m %= n
            elif m < 0 or m >= n:
                continue
            s += w[j] * lv[m]
            ws += w[j]
        out.append(math.exp(s / ws))
    return out


def mesh_points(M, count=4000, seed=13):
    """World-space vertices of the machine's meshes (evaluated), thinned to about `count`: the machine's real outline,
    where its bounding-box corners overstate its size on a wide lens close up."""
    import numpy as np
    if getattr(M, 'coll', None) is None:          # a Box subject (the add-on): its outline points, or the box itself
        pts = getattr(M, 'points', None)
        if pts is not None and len(pts):
            P = np.asarray(pts, dtype=np.float64)
            if len(P) > count:
                P = P[np.random.default_rng(seed).choice(len(P), count, replace=False)]
            return P
        g = np.linspace(0.0, 1.0, 9)
        lo, hi = np.array(tuple(M.mn)), np.array(tuple(M.mx))
        pts = [lo + (hi - lo) * np.array((a, b, c)) for a in g for b in g for c in g
               if min(a, 1 - a) == 0 or min(b, 1 - b) == 0 or min(c, 1 - c) == 0]
        return np.array(pts)
    dg = bpy.context.evaluated_depsgraph_get()
    chunks = []
    for ob in M.coll.all_objects:
        if ob.type != 'MESH' or ob.hide_render or not ob.visible_camera:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        nv = len(me.vertices)
        if nv:
            co = np.empty(nv * 3, dtype=np.float64)
            me.vertices.foreach_get('co', co)
            mw = np.array(ob.matrix_world, dtype=np.float64)
            chunks.append(co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
        ev.to_mesh_clear()
    P = np.concatenate(chunks)
    if len(P) > count:
        P = P[np.random.default_rng(seed).choice(len(P), count, replace=False)]
    # into the machine's frame (the rigs sit at M.C turned to its heading): x forward, y left, z up
    R = P - np.array((M.C.x, M.C.y, 0.0))
    F, L = np.array(tuple(M.F)), np.array(tuple(M.Lv))
    return np.stack((R @ F, R @ L, P[:, 2]), axis=1)


def fit_pts(P, lens, az, el, target, fill=0.72, aspect=16 / 9):
    """Distance along the view from (az, el) at which the points P fill `fill` of the frame round the target
    (closed form: x and y on screen do not change with the distance along the view, only the depth does)."""
    import numpy as np
    a, e = math.radians(az), math.radians(el)
    dirv = np.array((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    fwd = -dirv
    right = np.cross(fwd, (0.0, 0.0, 1.0))
    nr = np.linalg.norm(right)
    right = right / nr if nr > 1e-4 else np.array((math.sin(a), -math.cos(a), 0.0))
    up = np.cross(right, fwd)
    rel = P - np.asarray(target, dtype=np.float64)
    hw = fill * 18.0 / lens
    hh = hw / aspect
    need = np.maximum(np.abs(rel @ right) / hw, np.abs(rel @ up) / hh) - rel @ fwd
    return float(max(0.3, need.max()))


def dolly_zoom(M, n, lens_fn, az_fn, el_fn, tgt_fn, fill=0.72, closed=False, sigma=4.0, roll_fn=None):
    """A dolly zoom keyed per frame: the lens follows lens_fn(t), and the distance along the view from az_fn / el_fn
    is fitted every frame so the machine's own outline (its mesh, not its bounding box) keeps `fill` of the frame, then
    smoothed (in log space) so the fit never kinks. t runs 0..1 over the shot (0..1 is one loop when closed).
    roll_fn(t): the picture's turn about the view (needed looking straight down, where the level-horizon rig keeps the
    first frame's up and the fit assumes the picture turns with the orbit)."""
    r = R10.free_rig(M, lens_fn(0.0))
    r.cam.data.clip_end = 4000.0
    F = list(range(0, n + 2))
    ts = [((f - 1) / n) if closed else ((f - 1) / (n - 1)) for f in F]
    P = mesh_points(M)
    fl = fill if callable(fill) else (lambda t: fill)
    raw = [fit_pts(P, lens_fn(t), az_fn(t), el_fn(t), tuple(tgt_fn(t)), fill=fl(t)) for t in ts]
    if closed:
        core = gauss_log(raw[1:n + 1], sigma, closed=True)
        dist = [core[-1]] + core + [core[0]]
    else:
        dist = gauss_log(raw, sigma)
    data = {}
    for f, t, d in zip(F, ts, dist):
        a, e = math.radians(az_fn(t)), math.radians(el_fn(t))
        back = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
        data[f] = (Vector(tgt_fn(t)) + back * d, -back, lens_fn(t), d, roll_fn(t) if roll_fn else 0.0)

    def st(f):
        f0 = int(math.floor(f))
        f1 = min(f0 + 1, n + 1)
        u = f - f0
        p0, d0, l0, _, r0 = data[f0]
        p1, d1, l1, _, r1 = data[f1]
        return p0.lerp(p1, u), d0.lerp(d1, u), r0 + (r1 - r0) * u, l0 * (l1 / l0) ** u
    R11B.key_free_frames(r, n, st)
    r.dist_at = {f: data[f][3] for f in F}
    return r


def log_lens(a, b, u):
    return a * (b / a) ** u


@shot('X8-2', 'Flat to Deep, Smooth', 'KX033', 'X8', 'X8 smoothed: an even ease through the zoom that never stops, the size held steady, and no bump where the fit changed corner.', family='X', batch='X8s')
def X8_2(M):
    T = (0.0, 0.0, 0.45 * M.height)
    r = dolly_zoom(M, 90, lambda t: log_lens(600.0, 18.0, ease_go(t)), lambda t: 25.0 + 35.0 * ease_go(t), lambda t: 24.0, lambda t: T, fill=0.7)
    return dict(what=f'X8 smoothed: it ran on an accelerating curve that ended at full speed on 18 mm, and the fitted distance kinked around f60 where a different corner of the excavator set the size. Now the zoom eases through one smooth hump, slowest (but never stopped) at both ends, and the distance is fitted to the excavator\'s own outline instead of its bounding box and smoothed, so it holds its size without a bump and no longer shrinks as the lens widens: from a flat 600 mm look {r.dist_at[1]:.0f} m away to deep 18 mm perspective {r.dist_at[90]:.1f} m out.',
                recipe=['Lens 600 -> 18 mm on an ease that never stops (0.45x the average speed at both ends); distance fitted each frame so the excavator\'s own outline fills 70 % of the frame, then smoothed', f'24 deg down, orbit 25 -> 60 deg; {r.dist_at[1]:.0f} m -> {r.dist_at[90]:.1f} m', '90 frames'],
                _names=FPV_NAMES)


def wave01(t, k=1.0):
    """0 at t=0, 1 at t=1/(2k), back to 0 at t=1/k: a smooth round trip (cosine)."""
    return 0.5 - 0.5 * math.cos(TWO_PI * k * t)


@shot('X21', 'Flat to Deep and Back, Lap', 'KX033', None, 'A full lap round the excavator that dolly-zooms from flat 600 mm to deep 18 mm and back; loops.', family='X', kind='new', frames=270, batch='XZ1')
def X21(M):
    T = (0.0, 0.0, 0.45 * M.height)
    r = dolly_zoom(M, 270, lambda t: log_lens(600.0, 18.0, wave01(t)), lambda t: 25.0 + 360.0 * t, lambda t: 22.0 + 6.0 * math.sin(TWO_PI * t), lambda t: T, fill=0.68, closed=True)
    return dict(what=f'The X8 dolly zoom as a round trip on a full lap: it starts flat on a 600 mm lens {r.dist_at[1]:.0f} m away, unfolds into deep 18 mm perspective {min(r.dist_at.values()):.1f} m from the excavator by the far side of the lap, and folds back to flat by the time it comes round, keeping the excavator the same size the whole way; loops.',
                recipe=['Lens 600 -> 18 -> 600 mm (a cosine in log space), the excavator\'s outline fitted to 68 % of the frame every frame and smoothed', 'Orbit 360 deg, 16-28 deg down', '270 frames, loops'],
                _names=FPV_NAMES)


@shot('X22', 'Deep to Flat', 'SCL1000', None, 'X8 backwards: from deep 14 mm right in on the loader out to a flat 800 mm look from far away.', family='X', kind='new', frames=270, batch='XZ1')
def X22(M):
    T0 = Vector((0.9, 0.0, 0.5))
    T1 = Vector((0.1, 0.0, 0.55))
    r = dolly_zoom(M, 270, lambda t: log_lens(14.0, 800.0, ease_go(t)), lambda t: 210.0 + 55.0 * ease_go(t), lambda t: 30.0 - 10.0 * ease_go(t),
                   lambda t: T0.lerp(T1, sstep(0.0, 0.6, t)), fill=lambda t: 0.72 + 0.78 * (1.0 - sstep(0.0, 0.55, t)))
    return dict(what=f'The reverse of X8: it opens deep on 14 mm just behind the loader, looking along it past the operator\'s platform to the bucket with the back of the loader spilling out of the frame, and pulls all the way back to an 800 mm view {r.dist_at[270]:.0f} m away, where the loader and the floor grid go flat, turning 55 deg as it goes.',
                recipe=['Lens 14 -> 800 mm on an ease that never stops; the loader overfills the frame 1.5x at the start, the aim on its front corner, and settles to 72 % by mid-shot, the distance fitted to its outline every frame and smoothed', 'Orbit 210 -> 265 deg, 30 -> 20 deg down; aim slides from the front corner to the middle', '270 frames'],
                _names=FPV_NAMES)


@shot('X23', 'Flat to Deep, Spiral Up', 'JLG450AJ', None, 'Flat to deep while spiralling up and round the lift from a low side view to looking down on it.', family='X', kind='new', frames=270, batch='XZ1')
def X23(M):
    T = (0.4, 0.0, 0.45 * M.height)
    r = dolly_zoom(M, 270, lambda t: log_lens(600.0, 16.0, ease_go(t)), lambda t: -30.0 + 180.0 * ease_go(t), lambda t: 8.0 + 47.0 * sstep(0.0, 1.0, t), lambda t: T, fill=0.72)
    return dict(what='The flat-to-deep dolly zoom on a spiral: it starts on a flat 600 mm side view of the lift 8 deg up and comes in to 16 mm while it climbs to 55 deg and turns half way round, so the long boom unfolds from a flat drawing into a steep, deep look down along it.',
                recipe=['Lens 600 -> 16 mm; the lift\'s outline fitted to 72 % of the frame every frame and smoothed', 'Orbit -30 -> 150 deg, 8 -> 55 deg up', '270 frames'],
                _names=FPV_NAMES)


@shot('X24', 'Vertigo Lap, Twice', 'KX033', None, 'One lap round the excavator that dolly-zooms in and out twice, between deep 20 mm and a flat 240 mm; loops.', family='X', kind='new', frames=270, batch='XZ1')
def X24(M):
    T = (0.0, 0.0, 0.45 * M.height)
    r = dolly_zoom(M, 270, lambda t: log_lens(240.0, 20.0, wave01(t, 2.0)), lambda t: 0.0 + 360.0 * t, lambda t: 18.0, lambda t: T, fill=0.68, closed=True)
    return dict(what=f'The vertigo effect breathing on a lap: the camera rushes in while the lens widens, then backs off while it narrows, twice round, between a deep 20 mm {min(r.dist_at.values()):.1f} m out and a flattened 240 mm about {max(r.dist_at.values()):.0f} m out, the excavator the same size the whole time; loops.',
                recipe=['Lens 240 -> 20 -> 240 -> 20 -> 240 mm (two cosine cycles in log space)', 'Orbit 360 deg at 18 deg down; distance fitted and smoothed', '270 frames, loops'],
                _names=FPV_NAMES)


@shot('X25', 'Flat to Deep, Low', 'SCL1000', None, 'Flat to deep down at the floor: the grid lines go from parallel to racing away.', family='X', kind='new', frames=270, batch='XZ2')
def X25(M):
    T = (0.1, 0.0, 0.5)
    r = dolly_zoom(M, 270, lambda t: log_lens(600.0, 14.0, ease_go(t)), lambda t: 100.0 + 50.0 * ease_go(t), lambda t: 6.0 - 1.5 * ease_go(t), lambda t: T, fill=0.72)
    return dict(what='The flat-to-deep zoom down at floor level: on 600 mm the floor grid lies in flat parallel bands behind the loader, and as the lens widens to 14 mm and the camera comes in to a couple of metres, 70 cm off the floor, the grid lines fan out and race away under it.',
                recipe=['Lens 600 -> 14 mm; the loader\'s outline fitted to 72 % of the frame every frame and smoothed', 'Orbit 100 -> 150 deg, 6 -> 4.5 deg up', '270 frames'],
                _names=FPV_NAMES)


@shot('X26', 'Flat to Deep, Straight Down', 'JLG450AJ', None, 'Flat to deep looking straight down: from a flat plan view to a deep top-down with the boom reaching up at the lens.', family='X', kind='new', frames=270, batch='XZ2')
def X26(M):
    T = (0.4, 0.0, 0.5)
    r = dolly_zoom(M, 270, lambda t: log_lens(600.0, 16.0, ease_go(t)), lambda t: -90.0 + 90.0 * ease_go(t), lambda t: 88.0, lambda t: T, fill=0.72,
                   roll_fn=lambda t: -90.0 * ease_go(t))
    return dict(what='The dolly zoom looking straight down: it starts as a flat plan view of the lift from 600 mm high above, like a drawing, and comes down to 16 mm a few metres over it, so the boom, the platform and the counterweight rise up toward the lens in deep perspective while the picture turns a quarter round.',
                recipe=['Lens 600 -> 16 mm; the lift\'s outline fitted to 72 % of the frame every frame and smoothed', '88 deg down; the picture turns 90 deg', '270 frames'],
                _names=FPV_NAMES)


@shot('X27', 'Flat to Deep, Three Sides', 'KX033', None, 'Three dolly zooms in one loop: deep on the front, the side and the back, flattening out between as it swings round.', family='X', kind='new', frames=270, batch='XZ2')
def X27(M):
    T = (0.0, 0.0, 0.45 * M.height)
    deep = lambda t: wave01(t + 0.5 / 3.0, 3.0)                 # 1 (deep) at t = 0, 1/3, 2/3
    r = dolly_zoom(M, 270, lambda t: log_lens(400.0, 18.0, deep(t)), lambda t: 0.0 + 360.0 * (t - 0.35 * math.sin(TWO_PI * 3.0 * t) / (TWO_PI * 3.0)),
                   lambda t: 20.0, lambda t: T, fill=0.68, closed=True)
    return dict(what='Three dolly zooms on one lap: deep on 18 mm close to the front of the excavator, flattening to 400 mm as it swings far out and round, deep again on the side, flat, deep on the back, and round into the start; the swing between them is quickest while the picture is flattest, so the turns read as smooth slides; loops.',
                recipe=['Lens 18 -> 400 mm three times round (a cosine in log space), deep at 0, 120 and 240 deg', 'Orbit 360 deg at 20 deg down, quickest between the deep moments; distance fitted and smoothed', '270 frames, loops'],
                _names=FPV_NAMES)


@shot('X28', 'Deep on the Bucket to Flat Iso', 'SCL1000', None, 'Starts deep on 14 mm right at the bucket and pulls out into a flat isometric-looking view of the whole loader.', family='X', kind='new', frames=270, batch='XZ2')
def X28(M):
    B = Vector(M.poi['bucket']['center']) if 'bucket' in M.poi else Vector((1.0, 0.0, 0.25))
    T1 = Vector((0.1, 0.0, 0.55))
    r = dolly_zoom(M, 270, lambda t: log_lens(14.0, 600.0, ease_go(t)), lambda t: -20.0 + 65.0 * ease_go(t), lambda t: 12.0 + (ISO - 12.0) * sstep(0.0, 1.0, t),
                   lambda t: B.lerp(T1, sstep(0.0, 0.75, t)), fill=lambda t: 0.72 + 0.98 * (1.0 - sstep(0.0, 0.75, t)))
    return dict(what='It opens deep and close on the bucket on a 14 mm lens, the teeth big in the frame, and pulls out while the lens narrows to 600 mm and the view rises to the isometric angle, so the loader settles into a flat, model-like isometric picture by the end, the dolly zoom holding the size.',
                recipe=['Lens 14 -> 600 mm on an ease that never stops; aim slides from the bucket to the middle', 'Orbit -20 -> 45 deg, 12 -> 35.3 deg up; the loader overfills the frame 1.7x at the start, the bucket filling the view, and settles to 72 % as the aim slides off it; distance fitted to its outline every frame and smoothed', '270 frames'],
                _names=FPV_NAMES)


# =============================================================================== X: A38-15 / A38-16 and A50 in orthographic
def ortho_cuts(M, setups, n, E=2.6, m=0.45, el_min=2.5, crop=1.0):
    """R12.whip_cuts2's set-ups on an orthographic camera: the same azimuths, elevations, timing and tilts per set-up;
    the frame width is the perspective set-up's width at its target (distance x 36 / lens). Below el_min the floor would
    cut across the view, so low set-ups stay just above it."""
    bounds = [s[0] for s in setups] + [n + 1]

    def st(f):
        i, t, L = R11.seg_of(f, bounds)
        s = setups[i]
        (a0, a1), (e0, e1), (d0, d1), (tx, tz), ln, (be, bm) = s[2], s[3], s[4], s[5], s[6], s[7]
        dutch = s[8] if len(s) > 8 else 0.0
        u = R11B.o2b_p(min(max(t, -0.2), 1.2), E, m) if 0.0 <= t <= 1.0 else t
        d = d0 * (d1 / d0) ** u
        bank = bm + (be - bm) * (2 * t - 1) ** 2
        return dict(az=a0 + (a1 - a0) * u, el=max(el_min, e0 + (e1 - e0) * u), scale=crop * d * 36.0 / ln, t=(tx, 0.0, tz), roll=bank - dutch)
    r = R12.ortho_rig(M, st(1.0)['scale'])
    R12.key_ortho(r, n, st, cuts=bounds[1:-1])
    return r


def nine(looks):
    return [(1 + 20 * i, 20 * (i + 1), a, e, d, t, ln, (12, 3), dutch) for i, (a, e, d, t, ln, dutch) in enumerate(looks)]


@shot('X13', 'Ortho Cut Loop, Nine, Abstract', 'KX033', 'A38-15', 'Your A38-15 in orthographic: the nine abstract set-ups, Dutch tilts, top-down and long-lens sweeps, cut on the whips.', family='X', mb_pos='START', frames=180, batch='XC')
def X13(M):
    ortho_cuts(M, nine(R12.ABSTRACT9), 180)
    return dict(what='A38-15 as you kept it, shot with an orthographic camera: the same nine set-ups, angles, Dutch tilts and whip timing, each framed as wide as the perspective set-up was at the excavator, so the cut loop keeps its rhythm but every view is flat, like cutting between drawings of the excavator: the near top-down becomes a plan, the low whips become side elevations and the long-lens sweeps barely change.',
                recipe=[ORTHO_REC, 'Nine set-ups of 20 frames on a 2.6x / 0.45x Inverse S; widths = the perspective framing at the target', 'Dutch tilts -28 to +30 deg; the worm\'s-eye set-up held just above the floor (2.5 deg)', 'Shutter Position Start; 180 frames, loops'],
                _names=ORTHO_NAMES)


A38_16_LOOKS = [((160, 95), (12, 12), (5.0, 5.0), (0.1, 0.6), 22, 26.0), ((80, 15), (72, 64), (5.0, 4.6), (0.1, 0.3), 18, 0.0),
                ((0, -65), (-1, 3), (3.2, 3.2), (0.6, 0.9), 14, -20.0), ((-80, -145), (28, 16), (9.0, 8.0), (0.0, 0.6), 50, 0.0),
                ((40, -25), (4, 4), (2.6, 2.6), (1.0, 0.3), 16, 30.0), ((130, 65), (58, 40), (6.0, 5.0), (0.0, 0.5), 20, -24.0),
                ((50, -15), (6, 6), (2.8, 2.8), (-0.6, 1.0), 18, 14.0), ((-30, -95), (42, 26), (10.0, 8.5), (0.0, 0.5), 60, 0.0),
                ((250, 185), (2, 6), (3.6, 3.6), (0.0, 0.5), 16, -28.0)]


@shot('X14', 'Ortho Cut Loop, Nine, Abstract, Loader', 'SCL1000', 'A38-16', 'Your A38-16 in orthographic: the nine abstract set-ups round the loader, flat.', family='X', mb_pos='START', frames=180, batch='XC')
def X14(M):
    ortho_cuts(M, nine(A38_16_LOOKS), 180)
    return dict(what='A38-16 with an orthographic camera: the nine abstract set-ups round the loader with their angles, tilts and timing, each as wide as the perspective framing was, so the loader reads like a model being turned in front of a drafting camera.',
                recipe=[ORTHO_REC, 'Nine set-ups of 20 frames, 2.6x / 0.45x Inverse S; widths from the perspective framing', 'Shutter Position Start; 180 frames, loops'],
                _names=ORTHO_NAMES)


LIFT9 = [((150, 85), (14, 10), (11.0, 11.0), (0.4, 1.4), 24, 22.0), ((70, 5), (80, 70), (12.0, 11.0), (0.4, 0.8), 20, 0.0),
         ((-10, -75), (3, 6), (8.0, 8.0), (2.6, 1.0), 18, -20.0), ((-95, -160), (32, 20), (18.0, 16.0), (0.0, 1.2), 50, 0.0),
         ((40, -25), (5, 5), (6.5, 6.5), (2.8, 1.2), 18, 28.0), ((125, 60), (60, 44), (12.0, 10.0), (0.0, 1.2), 22, -24.0),
         ((45, -20), (10, 10), (7.0, 7.0), (-1.8, 1.6), 20, 12.0), ((-35, -100), (44, 28), (20.0, 17.0), (0.0, 1.2), 60, 0.0),
         ((245, 180), (3, 7), (8.5, 8.5), (0.4, 1.0), 18, -28.0)]


@shot('X15', 'Ortho Cut Loop, Nine, Abstract, Lift', 'JLG450AJ', 'A38-15', 'The nine abstract orthographic set-ups on the lift: plan, side elevations, tilted frames and long sweeps.', family='X', mb_pos='START', frames=180, batch='XC', kind='new')
def X15(M):
    ortho_cuts(M, nine(LIFT9), 180)
    return dict(what='The same abstract cut loop built for the lift in orthographic: a tilted whip past the platform, a plan view from straight above, a flat floor-level elevation of the boom, a long telephoto sweep, a close tilted pass on the platform, a high Dutch dive, a low detail whip on the counterweight, a wide sweep and a steep tilted elevation, cut on the whips.',
                recipe=[ORTHO_REC, 'Nine set-ups of 20 frames, 2.6x / 0.45x Inverse S', 'Dutch tilts -28 to +28 deg; widths from the perspective framing', 'Shutter Position Start; 180 frames, loops'],
                _names=ORTHO_NAMES)


GRAPHIC9 = [((135, 45), (ISO, ISO), (9.0, 9.0), (0.0, 1.0), 24, 0.0), ((45, -45), (88, 88), (10.0, 10.0), (0.0, 1.0), 24, 0.0),
            ((-45, -135), (3, 3), (8.0, 8.0), (0.0, 1.0), 24, 0.0), ((-135, -225), (ISO, ISO), (5.0, 5.0), (1.6, 0.4), 24, 0.0),
            ((135, 45), (60, 60), (12.0, 12.0), (0.0, 1.0), 24, 30.0), ((45, -45), (3, 3), (4.5, 4.5), (-1.6, 1.4), 24, 0.0),
            ((-45, -135), (ISO, ISO), (9.0, 9.0), (0.0, 1.0), 24, -30.0), ((-135, -225), (88, 88), (6.0, 6.0), (0.6, 1.0), 24, 0.0),
            ((135, 45), (20, 20), (14.0, 14.0), (0.0, 1.0), 24, 0.0)]


@shot('X16', 'Ortho Cut Loop, Nine, Drawing Angles', 'KX033', 'A38-15', 'Nine orthographic set-ups cut on the whips, each on a pure drawing angle: isometric, plan, flat elevation, tilted iso, close crops.', family='X', mb_pos='START', frames=180, batch='XC', kind='new')
def X16(M):
    ortho_cuts(M, nine(GRAPHIC9), 180, el_min=2.5)
    return dict(what='An abstract cut loop made for the orthographic look: every set-up sweeps exactly a quarter turn on a pure drawing angle (the isometric angle, straight down as a plan, a flat elevation 3 deg up, 60 deg down) and alternates wide views, close crops on the bucket and the counterweight, and frames tilted 30 deg, cut on the whips.',
                recipe=[ORTHO_REC, 'Nine set-ups of 20 frames, each 90 deg on a 2.6x / 0.45x Inverse S', 'Elevations 3, 35.3, 60 and 88 deg; tilts +-30 deg; widths 4.5-14 m x 1.5', 'Shutter Position Start; 180 frames, loops'],
                _names=ORTHO_NAMES)


def sample_rig(r, n, T):
    """Per-frame (az, el, dist, roll, lens) of an orbit rig, read from its evaluated world matrix (the bank is the
    camera's roll about its view axis)."""
    sc = bpy.context.scene
    out = {}
    Tv = Vector(T)
    for f in range(0, n + 2):
        sc.frame_set(f)
        mw = r.cam.matrix_world
        P = r.base.matrix_world.inverted() @ mw.translation
        R3 = (r.base.matrix_world.inverted().to_3x3() @ mw.to_3x3()).normalized()
        fwd = R3 @ Vector((0, 0, -1))
        up = R3 @ Vector((0, 1, 0))
        Z = Vector((0, 0, 1))
        up0 = (Z - fwd * Z.dot(fwd)).normalized()
        right0 = fwd.cross(up0)
        roll = math.degrees(math.atan2(up.dot(right0), up.dot(up0)))
        v = P - Tv
        d = v.length
        out[f] = (math.degrees(math.atan2(v.y, v.x)), math.degrees(math.asin(max(-1.0, min(1.0, v.z / d)))), d, roll, r.cam.data.lens)
    return out


def remove_rig(r):
    objs = [r.base] + list(r.base.children_recursive)
    cams = [o.data for o in objs if o.type == 'CAMERA']
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for c in cams:
        if c.users == 0:
            bpy.data.cameras.remove(c)


def ortho_slingshot(M, args, kwargs, n=180, el_k=1.6, el_add=8.0, wk=1.0):
    """R11.slingshot_loop's motion with an orthographic camera: the perspective rig is built, read back frame by frame
    and replaced by an orthographic one on the same azimuths and roll. Wind-ups rise to a high view and widen the frame,
    whips drop to a near-flat view and close in (width = distance x 36 / lens), the bank becomes the roll."""
    target = args[10]
    r, whip = R11.slingshot_loop(M, *args, **kwargs)
    S = sample_rig(r, n, target)
    remove_rig(r)
    first = S[1]
    o = R12.ortho_rig(M, wk * first[2] * 36.0 / first[4])

    def st(f):
        f0 = int(math.floor(f))
        f1 = min(f0 + 1, n + 1)
        u = f - f0
        a0, e0, d0, r0, l0 = S[f0]
        a1, e1, d1, r1, l1 = S[f1]
        da = (a1 - a0 + 180.0) % 360.0 - 180.0
        az, el = a0 + da * u, e0 + (e1 - e0) * u
        d, ln, roll = d0 + (d1 - d0) * u, l0 + (l1 - l0) * u, r0 + (r1 - r0) * u
        return dict(az=az, el=max(2.5, el_add + el_k * el), scale=wk * d * 36.0 / ln, t=tuple(target), roll=-roll)
    R12.key_ortho(o, n, st)
    els = [max(2.5, el_add + el_k * S[f][1]) for f in range(1, n + 1)]
    ws = [wk * S[f][2] * 36.0 / S[f][4] for f in range(1, n + 1)]
    return o, whip, (min(els), max(els)), (min(ws), max(ws))


@shot('X17', 'Ortho Slingshot, Three Whips', 'SCL1000', 'A50-5', 'Your A50-5 in orthographic: three slingshot whips round the loader, the wind-ups rising and widening, the whips dropping flat and close.', family='X', frames=180, batch='XS')
def X17(M):
    o, whip, els, ws = ortho_slingshot(M, (3, 30.0, -1, 14.0, 3.6, 6.4, 3.2, 0.8, 1.8, 0.6, (0.1, 0.0, 0.55)), dict(lens=24))
    return dict(what='A50-5 as you kept it, with an orthographic camera: the same three 60-frame slingshots on the same timing, the wind-up rising to a high view and widening the frame as it pulls back, then each whip dropping to a near-flat side view, closing in and banking as it whips the full turn round the loader; loops.',
                recipe=[ORTHO_REC, f'A50-5\'s three slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m, the bank as the roll', '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X18', 'Ortho Slingshot, Punch', 'KX033', 'A50-6', 'Your A50-6 in orthographic: each whip round the excavator lands on a punch in.', family='X', frames=180, batch='XS')
def X18(M):
    o, whip, els, ws = ortho_slingshot(M, (2, 20.0, -1, 16.0, 7.0, 12.0, 6.0, 1.2, 3.0, 0.9, (0.0, 0.0, 1.1)), dict(lens=24, lens_punch=(24.0, 34.0)))
    return dict(what='A50-6 with an orthographic camera: the two slingshots round the excavator, each whip landing on a punch in (the frame narrows by about 30 % in two frames and eases back out), the wind-ups rising and widening; loops.',
                recipe=[ORTHO_REC, f'A50-6\'s slingshots and lens punch, as the frame width: {ws[0]:.1f}-{ws[1]:.1f} m; elevation {els[0]:.0f}-{els[1]:.0f} deg', '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X19', 'Ortho Slingshot, Low, Other Way', 'JLG450AJ', 'A50-7', 'Your A50-7 in orthographic: the slingshot round the lift the other way, whipping through a flat floor-level view.', family='X', frames=180, batch='XS')
def X19(M):
    o, whip, els, ws = ortho_slingshot(M, (2, 200.0, 1, 18.0, 9.0, 13.0, 7.4, 1.4, 3.2, 0.4, (0.4, 0.0, 1.0)), dict(lens=22, bank=26.0), el_add=4.0, wk=0.78)
    return dict(what='A50-7 with an orthographic camera: the lift slingshot the other way round, winding up to a high view and whipping through a flat elevation just above the floor, banking as it goes; loops.',
                recipe=[ORTHO_REC, f'A50-7\'s slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X20', 'Ortho Slingshot, High Throw', 'SCL1000', 'A50-8', 'Your A50-8 in orthographic: the big throw, winding up to a steep view and whipping flat and close.', family='X', frames=180, batch='XS')
def X20(M):
    o, whip, els, ws = ortho_slingshot(M, (2, 30.0, -1, 20.0, 3.6, 9.0, 3.0, 0.8, 4.5, 0.3, (0.1, 0.0, 0.55)), dict(lens=22, bank=28.0), el_k=1.4)
    return dict(what='A50-8 with an orthographic camera: the big throw winds up to a steep, wide view from high above, then whips down to a flat side view and closes in tight as it whips round; loops.',
                recipe=[ORTHO_REC, f'A50-8\'s slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', '180 frames, loops'],
                _names=ORTHO_NAMES)


# =============================================================================== A45: the drone inspection as a loop
def inspect_loop(M, pts, aims, n=270, lens=14.0, corner=0.3, bank_k=0.25, max_bank=12.0, pitch=(40.0, 56.0)):
    """A45-8's drone inspection on a closed path: the same steady drone view (level horizon, slight bank, yaw smoothed,
    pitch limited), the aim sliding from detail to detail by path fraction and back to the first, so the last frame
    runs into frame 1; slower through the tight turns."""
    av = [(fr, Vector(q)) for fr, q in aims] + [(1.0, Vector(aims[0][1]))]

    def aim(fr, pos, tan):
        fr = fr % 1.0
        for (f0, q0), (f1, q1) in zip(av, av[1:]):
            if f0 <= fr <= f1:
                return q0.lerp(q1, sstep(f0, f1, fr))
        return av[0][1]
    aim.steady = (9.0, pitch[0], pitch[1])
    return R11.fpv_loop2(M, pts, n, aim, lens=lens, bank_k=bank_k, max_bank=max_bank, corner=corner, dir_sigma=4.0)


LOOP_REC = '14 mm, flown like a drone (level horizon, slight bank, yaw smoothed, never looks more than 56 deg down); 270 frames, seamless loop'


@shot('A45-11', 'Drone Inspection Loop, Excavator', 'KX033', 'A45-8', 'Your A45-8 as a seamless loop: round the excavator up close and back into its start.', frames=270, batch='A45L')
def A45_11(M):
    r = inspect_loop(M, [(3.4, -1.3, 0.5), (2.75, -0.2, 0.45), (2.55, 0.75, 0.62), (1.5, 0.95, 1.0), (0.6, 0.95, 1.9), (0.5, 0.85, 2.9),
                         (0.4, -0.3, 3.7), (-0.2, -1.45, 3.3), (-1.2, -1.7, 2.4), (-2.1, -1.8, 1.5), (-3.15, -0.6, 1.0), (-3.1, 1.0, 0.9),
                         (-1.9, 1.7, 0.75), (-0.7, 1.65, 0.6), (0.9, 1.6, 0.6), (2.5, 1.75, 1.0), (3.9, 0.7, 1.4), (4.1, -0.7, 1.0)],
                     [(0.0, (1.8, -0.2, 0.3)), (0.08, (1.6, -0.2, 0.4)), (0.16, (1.3, -0.2, 0.9)), (0.24, (1.1, -0.13, 2.05)), (0.33, (0.4, -0.3, 2.2)),
                      (0.42, (-0.6, 0.0, 1.9)), (0.52, (-1.6, 0.0, 1.1)), (0.62, (-1.3, 0.64, 0.73)), (0.72, (-0.5, 0.7, 0.35)), (0.83, (0.6, 0.3, 0.6)), (0.93, (1.6, 0.0, 0.7))])
    return dict(what='A45-8\'s inspection closed into a loop: low past the bucket teeth, up the arm past the Kubota logo, over the top of the boom, down the right side of the cab, round the counterweight, back along the left track and round the front of the bucket into its own start, at a steady drone pace, the view sliding from detail to detail and back to the bucket; it loops with no cut.',
                recipe=[f'Closed {r.path_length:.0f} m path 0.5-0.9 m off the excavator; {r.min_speed:.1f}-{r.peak_speed:.1f} m/s, slower in the tight turns', 'Aim: bucket -> arm -> logo -> boom -> cab -> counterweight -> decal -> tracks -> front -> bucket', LOOP_REC],
                _names=FPV_NAMES)


@shot('A45-12', 'Drone Inspection Loop, Excavator, From Above', 'KX033', 'A45-8', 'The excavator inspection loop the other way: down the boom to the bucket, low round the front and along the tracks, and up over the back of the cab.', frames=270, batch='A45L')
def A45_12(M):
    r = inspect_loop(M, [(0.3, -1.0, 3.55), (1.2, -1.4, 3.0), (2.25, -1.3, 1.95), (2.95, -0.95, 0.9), (3.35, 0.0, 0.55), (2.95, 1.1, 0.6), (1.8, 1.75, 0.55),
                         (0.2, 1.8, 0.6), (-1.4, 1.8, 0.8), (-3.05, 1.15, 1.2), (-3.25, -0.4, 1.7), (-2.75, -1.45, 2.6), (-1.6, -1.1, 3.5), (-0.5, -1.0, 3.6)],
                     [(0.0, (1.5, -0.3, 1.9)), (0.09, (2.0, -0.3, 1.3)), (0.18, (1.9, -0.2, 0.5)), (0.27, (1.9, 0.0, 0.3)), (0.36, (1.4, 0.4, 0.4)),
                      (0.46, (0.2, 0.7, 0.35)), (0.56, (-1.2, 0.6, 0.6)), (0.66, (-1.7, 0.0, 1.0)), (0.76, (-1.2, -0.3, 1.8)), (0.88, (0.6, -0.3, 2.3))])
    return dict(what='A second excavator inspection loop, flown the other way round: from high along the right of the boom it slides down past the arm to the bucket, swings low across the teeth, runs back along the left track to the rear, and climbs up past the back corner of the cab, looking along the boom, into its start; loops with no cut.',
                recipe=[f'Closed {r.path_length:.0f} m path; {r.min_speed:.1f}-{r.peak_speed:.1f} m/s', 'Aim: boom -> arm -> bucket -> teeth -> tracks -> counterweight -> cab -> boom', LOOP_REC],
                _names=FPV_NAMES)


@shot('A45-13', 'Drone Inspection Loop, Loader', 'SCL1000', 'A45-8', 'An inspection loop round the loader: across the bucket, down the left side, round the back, over the roof and down the right front corner into its start.', frames=270, batch='A45L')
def A45_13(M):
    r = inspect_loop(M, [(2.25, -0.95, 0.5), (2.3, 0.0, 0.45), (2.15, 0.95, 0.5), (1.0, 1.2, 0.65), (-0.4, 1.2, 0.8), (-1.7, 1.25, 1.0), (-2.35, 0.4, 1.4),
                         (-2.05, -0.45, 2.1), (-0.8, -0.15, 2.3), (0.3, -0.45, 2.2), (1.15, -1.05, 1.75), (1.85, -1.35, 1.05)],
                     [(0.0, (1.25, 0.0, 0.22)), (0.1, (1.2, 0.3, 0.3)), (0.2, (0.6, 0.45, 0.5)), (0.32, (-0.4, 0.45, 0.6)), (0.44, (-1.3, 0.0, 0.8)),
                      (0.56, (-0.6, 0.0, 1.2)), (0.68, (0.9, -0.1, 0.9)), (0.8, (1.1, 0.0, 0.5)), (0.9, (1.2, -0.1, 0.3))], corner=0.35)
    return dict(what='The inspection as a loop on the loader: across the bucket teeth, down the left side half a metre off the track, round the rear door, up over the roof looking down on it, then off the right side past the arms and down round the right corner of the bucket into its start, turning to keep the bucket in view; loops with no cut.',
                recipe=[f'Closed {r.path_length:.0f} m path 0.5-0.75 m off the loader (0.7 m over the roof); {r.min_speed:.1f}-{r.peak_speed:.1f} m/s', 'Aim: bucket -> left side -> track -> rear -> roof -> arms -> bucket', LOOP_REC],
                _names=FPV_NAMES)


@shot('A45-14', 'Drone Inspection Loop, Lift', 'JLG450AJ', 'A45-8', 'An inspection loop round the lift: past the platform, along the boom, round the hood and the wheels, and up over the boom back to the platform.', frames=270, batch='A45L')
def A45_14(M):
    r = inspect_loop(M, [(4.6, 0.9, 1.5), (4.1, -0.4, 1.2), (3.75, -1.7, 1.4), (2.0, -1.55, 1.5), (0.4, -1.4, 2.0), (-1.6, -1.7, 2.25), (-3.3, -1.95, 1.5),
                         (-4.2, -0.3, 1.2), (-3.95, 1.75, 1.05), (-2.2, 1.95, 0.75), (-0.8, 1.9, 0.9), (0.8, 1.7, 1.6), (2.1, 1.6, 2.4), (3.3, 1.5, 2.3)],
                     [(0.0, (2.8, 0.3, 1.0)), (0.1, (2.9, 0.0, 1.0)), (0.19, (2.6, -0.5, 1.2)), (0.29, (1.3, 0.0, 1.0)), (0.39, (-0.4, 0.0, 1.9)),
                      (0.49, (-1.7, 0.0, 1.5)), (0.59, (-2.4, 0.0, 1.0)), (0.69, (-1.7, 0.6, 0.45)), (0.79, (0.6, 0.0, 1.0)), (0.9, (2.2, 0.0, 1.3))])
    return dict(what='A looping inspection of the lift: past the platform and round its front, along the right side of the boom, over the turntable, round the hood and down past the rear wheel, back along the left side low past the wheels, then up over the boom to the platform and round into its start; loops with no cut.',
                recipe=[f'Closed {r.path_length:.0f} m path; {r.min_speed:.1f}-{r.peak_speed:.1f} m/s', 'Aim: platform -> boom -> turntable -> hood -> wheels -> boom -> platform', LOOP_REC],
                _names=FPV_NAMES)


ORDER = ['A18b-19', 'A18b-20', 'A18b-21', 'A38-17', 'A38-18', 'A38-19', 'A38-20', 'X8-2', 'X13', 'X14', 'X15', 'X16', 'X17', 'X18', 'X19', 'X20',
         'A45-11', 'A45-12', 'A45-13', 'A45-14', 'X21', 'X22', 'X23', 'X24', 'X25', 'X26', 'X27', 'X28']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
