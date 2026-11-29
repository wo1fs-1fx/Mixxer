"""
shots_r15.py - round 15 orthographic fixes: X17-3 and X20-2 still read as jittery between the snaps.

What it was: the orthographic camera sits 40 m back along its view and was keyed once a frame (location and rotation,
Linear). Between two keys Blender moves it in a straight line (a chord of the 40 m circle) and blends the Euler angles,
so mid-frame it is not aimed at the machine: in a 28 deg/frame whip the machine slides up to 76 px off centre and back
inside every frame (34 px in X20). The frames themselves are exact, which is why X17-4 (no blur) looked clean, but the
motion blur renders those in-between moments, so every whip shook. Keying 8 times a frame cuts the drift to about 1 px.
X20's whips also dipped the view onto its 2.5 deg floor and stopped there with a kink; the floor is now soft.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from .shotlab import K
from . import shots_r11 as R11
from . import shots_r12 as R12
from . import shots_r13 as R13
from . import shots_r14 as R14

ROUND = 15
SHOTS = {}
ORTHO_NAMES = R12.ORTHO_NAMES
SUB = 8


def shot(sid, title, machine, base, note, family='X', props=(), mb_pos='CENTER', kind='iteration', frames=180, batch=None, **extra):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch, **extra)
        return fn
    return deco


def key_ortho_sub(r, n, state, sub=SUB):
    """R12.key_ortho keyed `sub` times a frame (Linear), so the camera stays on its 40 m sphere and aimed at the target
    in between frames too (motion blur renders those moments)."""
    lk, rk, sk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}, []
    prev = None
    for i in range(0, (n + 1) * sub + 1):
        f = i / float(sub)
        s = state(f)
        R = R12.ortho_R(s['az'], s['el'], s.get('roll', 0.0))
        pos = Vector(s['t']) + R12.ortho_back(s['az'], s['el']) * s.get('dist', R12.ODIST)
        e = R.to_euler('XYZ', prev) if prev is not None else R.to_euler('XYZ')
        prev = e
        for k in range(3):
            lk[k].append(K(f, pos[k], interp='LINEAR'))
            rk[k].append(K(f, e[k], interp='LINEAR'))
        sk.append(K(f, s['scale'], interp='LINEAR'))
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)
    SL.anim(r.cam.data, 'ortho_scale', 0, sk, deg=False)
    return r


def soft_floor(x, floor=2.5, s=1.6):
    """max(floor, x) without the kink: eases onto the floor over a few degrees."""
    z = (x - floor) / s
    return floor + s * (math.log1p(math.exp(z)) if z < 30 else z)


def ortho_slingshot_sub(M, args, kwargs, n=180, el_k=1.6, el_add=8.0, wk=1.0, sub=SUB):
    """R13.ortho_slingshot with the perspective rig read `sub` times a frame and the orthographic camera keyed as often,
    and a soft floor under the elevation."""
    target = args[10]
    r, whip = R11.slingshot_loop(M, *args, **kwargs)
    fs = [i / float(sub) for i in range(0, (n + 1) * sub + 1)]
    S = R14.sample_rig_at(r, [f if f >= 1.0 else f + n for f in fs], target)      # before frame 1: the loop's last frame
    R13.remove_rig(r)
    first = S[sub]
    o = R12.ortho_rig(M, wk * first[2] * 36.0 / first[4])

    def st(f):
        i = int(round(f * sub))
        a, e, d, roll, ln = S[i]
        return dict(az=a, el=soft_floor(el_add + el_k * e), scale=wk * d * 36.0 / ln, t=tuple(target), roll=-roll)
    # unwrap the azimuth so consecutive samples never jump 360 deg
    acc, prev = [], None
    for a, e, d, roll, ln in S:
        if prev is not None:
            a = prev + ((a - prev + 180.0) % 360.0 - 180.0)
        acc.append((a, e, d, roll, ln))
        prev = a
    S = acc
    key_ortho_sub(o, n, st, sub)
    els = [soft_floor(el_add + el_k * S[i][1]) for i in range(sub, (n + 1) * sub, sub)]
    ws = [wk * S[i][2] * 36.0 / S[i][4] for i in range(sub, (n + 1) * sub, sub)]
    return o, whip, (min(els), max(els)), (min(ws), max(ws))


X17_ARGS = R14.X17_ARGS
X20_ARGS = (2, 30.0, -1, 20.0, 3.6, 9.0, 3.0, 0.8, 4.5, 0.3, (0.1, 0.0, 0.55))
CLEAN = dict(mb_steps=16, mb_max=128, shutter=0.25)
CLEAN_REC = 'Clean blur: Motion Blur Steps 16, Max Blur 128 px, Shutter 0.25, on a camera keyed 8 times a frame so the blur follows the real path'
SUB_REC = 'The orthographic camera keyed 8 times a frame (it sits 40 m back, so keyed once a frame it slid off the machine between frames and the blur shook)'


@shot('X17-5', 'Ortho Slingshot, Clean Snaps, Steady', 'SCL1000', 'X17-3', 'X17-3 with the shake between the snaps fixed: the camera now stays aimed at the loader in between frames, so the blur follows the whip.', batch='XB', **CLEAN)
def X17_5(M):
    o, whip, els, ws = ortho_slingshot_sub(M, (3,) + X17_ARGS, dict(lens=24))
    return dict(what='X17 with clean snaps, take two. The jitter you saw was the camera drifting off the loader between frames (it sits 40 m back and was keyed once a frame), which only the motion blur shows. Keyed 8 times a frame it stays on the loader all the way through each whip, so the short streak follows the turn; loops.',
                recipe=[R12.ORTHO_REC, f'X17\'s three slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', SUB_REC, CLEAN_REC, '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X20-3', 'Ortho Slingshot, High Throw, Steady', 'SCL1000', 'X20-2', 'X20-2 with the shake between the snaps fixed, and the dive onto the flat view eased instead of stopping on its floor.', batch='XB', **CLEAN)
def X20_3(M):
    o, whip, els, ws = ortho_slingshot_sub(M, X20_ARGS, dict(lens=22, bank=28.0), el_k=1.4)
    return dict(what='X20 with the jitter fixed: the camera stays aimed at the loader between frames (keyed 8 times a frame), so the blur on each whip follows the turn instead of shaking, and the dive to the flat side view eases onto its lowest angle instead of stopping on it; loops.',
                recipe=[R12.ORTHO_REC, f'X20\'s slingshots: elevation {els[0]:.1f}-{els[1]:.0f} deg (eased onto a 2.5 deg floor), width {ws[0]:.1f}-{ws[1]:.1f} m', SUB_REC, CLEAN_REC, '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X20-4', 'Ortho Slingshot, High Throw, Sharp', 'SCL1000', 'X20-2', 'X20 with no motion blur at all, like the X17-4 you kept: every frame sharp.', batch='XB', mb_off=True)
def X20_4(M):
    o, whip, els, ws = ortho_slingshot_sub(M, X20_ARGS, dict(lens=22, bank=28.0), el_k=1.4)
    return dict(what='X20 the way you kept X17-4: no motion blur, so every frame of the big throw is sharp and the whips snap round in crisp poses; the dive onto the flat view eased; loops.',
                recipe=[R12.ORTHO_REC, f'X20\'s slingshots: elevation {els[0]:.1f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', 'Motion blur off', '180 frames, loops'],
                _names=ORTHO_NAMES)


ORDER = ['X17-5', 'X20-3', 'X20-4']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
