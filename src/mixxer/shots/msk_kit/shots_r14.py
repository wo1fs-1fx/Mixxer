"""
shots_r14.py - round 14 orthographic slingshots: X17 on a 120 bpm beat (X17-2), X17 with clean snaps (X17-3 short
blur, X17-4 none), and X18 and X20 without the jitter on the snaps (X18-2, X20-2).

The jitter in X18 and X20 (and the heavy smear in X17's whips) is EEVEE's motion blur, not the camera: by default it
blurs each pixel along one straight line per frame, worked out from where the pixel was a frame before and will be a
frame after, and caps the blur at 32 pixels. A whip turning 20-35 deg in a frame swings the edges of the machine
through long arcs, so the straight blur breaks into shards and steps from frame to frame. Setting Motion Blur > Steps
splits every frame's shutter into that many sub-steps, each blurred on its own, so the streak follows the arc; a
higher Max Blur lets it run its full length.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import shots_r11 as R11
from . import shots_r12 as R12
from . import shots_r13 as R13
from . import beatcore as BC

ROUND = 14
SHOTS = {}
ORTHO_NAMES, ORTHO_REC = R12.ORTHO_NAMES, R12.ORTHO_REC


def shot(sid, title, machine, base, note, family='X', props=(), mb_pos='CENTER', kind='iteration', frames=180, batch=None, **extra):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch, **extra)
        return fn
    return deco


def sample_rig_at(r, frames, T):
    """(az, el, dist, roll, lens) of an orbit rig at any (fractional) frames, as R13.sample_rig."""
    sc = bpy.context.scene
    Tv = Vector(T)
    out = []
    for F in frames:
        f0 = int(math.floor(F))
        sc.frame_set(f0, subframe=F - f0)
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
        out.append((math.degrees(math.atan2(v.y, v.x)), math.degrees(math.asin(max(-1.0, min(1.0, v.z / d)))), d, roll, r.cam.data.lens))
    return out


def whip_peak(r, n, T, cycles):
    """Fractional frame of the fastest point of the first whip (the azimuth speed peak), from quarter-frame samples
    and a parabola through the top three."""
    L = n / float(cycles)
    fs = [1.0 + 0.25 * i for i in range(int(4 * L) + 1)]
    S = sample_rig_at(r, fs, T)
    sp = []
    for i in range(1, len(S)):
        da = (S[i][0] - S[i - 1][0] + 180.0) % 360.0 - 180.0
        sp.append((0.5 * (fs[i] + fs[i - 1]), abs(da) / 0.25))
    k = max(range(1, len(sp) - 1), key=lambda i: sp[i][1])
    (x0, y0), (x1, y1), (x2, y2) = sp[k - 1], sp[k], sp[k + 1]
    den = y0 - 2 * y1 + y2
    off = 0.0 if den == 0 else 0.5 * (y0 - y2) / den
    return x1 + off * 0.25, y1


def ortho_slingshot_beat(M, args, kwargs, n, cycles, el_k=1.6, el_add=8.0, wk=1.0):
    """R13.ortho_slingshot retimed onto a beat: the loop is read from a later frame, so the fastest point of every whip
    lands on frame 1 + k n / cycles (a downbeat when n / cycles is a bar)."""
    target = args[10]
    r, whip = R11.slingshot_loop(M, *args, **kwargs)
    peak, vmax = whip_peak(r, n, target, cycles)
    shift = peak - 1.0
    src = [((f - 1 + shift) % n) + 1 for f in range(0, n + 2)]
    S = dict(zip(range(0, n + 2), sample_rig_at(r, src, target)))
    R13.remove_rig(r)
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
    return o, whip, (min(els), max(els)), (min(ws), max(ws)), shift, vmax


X17_ARGS = (30.0, -1, 14.0, 3.6, 6.4, 3.2, 0.8, 1.8, 0.6, (0.1, 0.0, 0.55))
CLEAN = dict(mb_steps=8, mb_max=128, shutter=0.25)    # from the round-14 blur test on X18's whip (see the module notes)
CLEAN_REC = 'Clean blur: Motion Blur Steps 8, Max Blur 128 px and Shutter 0.25 (half the usual), so each whip streaks smoothly along its arc instead of smearing into shards'
CRISP = dict(mb_steps=16, mb_max=128, shutter=0.15)   # X17 whips at up to 28 deg/frame: a shorter shutter still to read clean
CRISP_REC = 'Short, clean blur: Motion Blur Steps 16, Max Blur 128 px and Shutter 0.15 (under a third of the usual), so the loader stays readable through the whips with a short streak'


@shot('X17-2', 'Ortho Slingshot, 120 bpm', 'SCL1000', 'X17', 'X17 on a 120 bpm beat: four slingshots in four bars, the fastest point of every whip right on the downbeat.', frames=192, batch='XB')
def X17_2(M):
    o, whip, els, ws, shift, vmax = ortho_slingshot_beat(M, (4,) + X17_ARGS, dict(lens=24, n=192), 192, 4)
    BC_markers(120, 192)
    return dict(what='Your X17 with the same heavy blur you liked, locked to a 4/4 beat at 120 bpm: four slingshots in 192 frames, one a bar, each winding up, whipping the full turn round the loader and drifting, with the fastest point of every whip exactly on the downbeat (f1, f49, f97, f145); loops on the bar.',
                recipe=[ORTHO_REC, '120 bpm at 24 fps: a bar every 48 frames; one slingshot a bar, the whip peaking on beat 1',
                        f'X17\'s slingshot, a bar long instead of 60 frames (so a little quicker): elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m, the bank as the roll',
                        'Default motion blur kept (the heavy smear you liked); 192 frames, loops; timeline markers on every beat'],
                _names=ORTHO_NAMES, bpm=120, cuts=[], hits=[[1 + 48 * k, 'whip'] for k in range(4)])


def BC_markers(bpm, n):
    sc = bpy.context.scene
    for name, fr in BC.markers(bpm, n):
        sc.timeline_markers.new(name, frame=fr)


@shot('X17-3', 'Ortho Slingshot, Clean Snaps', 'SCL1000', 'X17', 'X17 with clean snaps: the same three slingshots, each whip a short smooth streak instead of the heavy smear.', frames=180, batch='XB', **CRISP)
def X17_3(M):
    o, whip, els, ws = R13.ortho_slingshot(M, (3,) + X17_ARGS, dict(lens=24))
    return dict(what='Your X17 exactly as it moves, with clean snaps: the three slingshots round the loader, but the motion blur is cut to a short streak that follows each whip\'s arc, so the loader stays readable all the way through the whip instead of smearing out between the poses; loops.',
                recipe=[ORTHO_REC, f'X17\'s three slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', CRISP_REC, '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X17-4', 'Ortho Slingshot, Sharp Snaps', 'SCL1000', 'X17', 'X17 with no motion blur at all: every frame of the whips sharp, so they read as a staccato snap.', frames=180, batch='XB', mb_off=True)
def X17_4(M):
    o, whip, els, ws = R13.ortho_slingshot(M, (3,) + X17_ARGS, dict(lens=24))
    return dict(what='The other way to read clean: X17 with motion blur switched off, so every frame is sharp and each whip (up to 28 deg a frame) snaps round in a run of crisp poses, a staccato strobe instead of a streak. Blur can be added later in the edit if you want it back; loops.',
                recipe=[ORTHO_REC, f'X17\'s three slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', 'Motion blur off', '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X18-2', 'Ortho Slingshot, Punch, Clean', 'KX033', 'X18', 'X18 without the jitter: the same two slingshots and punches, with clean motion blur on the snaps.', frames=180, batch='XB', **CLEAN)
def X18_2(M):
    o, whip, els, ws = R13.ortho_slingshot(M, (2, 20.0, -1, 16.0, 7.0, 12.0, 6.0, 1.2, 3.0, 0.9, (0.0, 0.0, 1.1)), dict(lens=24, lens_punch=(24.0, 34.0)))
    return dict(what='X18 with the jitter on the snaps fixed: the same two slingshots round the excavator, each whip landing on a punch in, but the motion blur now follows the whip\'s arc smoothly instead of breaking into shards that flicker from frame to frame; loops.',
                recipe=[ORTHO_REC, f'X18\'s slingshots and punch: width {ws[0]:.1f}-{ws[1]:.1f} m, elevation {els[0]:.0f}-{els[1]:.0f} deg', CLEAN_REC, '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X20-2', 'Ortho Slingshot, High Throw, Clean', 'SCL1000', 'X20', 'X20 without the jitter: the same big throw, with clean motion blur on the snaps.', frames=180, batch='XB', **CLEAN)
def X20_2(M):
    o, whip, els, ws = R13.ortho_slingshot(M, (2, 30.0, -1, 20.0, 3.6, 9.0, 3.0, 0.8, 4.5, 0.3, (0.1, 0.0, 0.55)), dict(lens=22, bank=28.0), el_k=1.4)
    return dict(what='X20 with the jitter on the snaps fixed: the same big throw from a steep, wide view down to a flat side view close in, but the whips now streak smoothly instead of flickering; loops.',
                recipe=[ORTHO_REC, f'X20\'s slingshots: elevation {els[0]:.0f}-{els[1]:.0f} deg, width {ws[0]:.1f}-{ws[1]:.1f} m', CLEAN_REC, '180 frames, loops'],
                _names=ORTHO_NAMES)


ORDER = ['X17-2', 'X17-3', 'X17-4', 'X18-2', 'X20-2']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
