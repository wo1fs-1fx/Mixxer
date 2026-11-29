"""
shots_r11c.py - round 11, part c: the cut shots (C1-C48).

Your idea from round 11: O2b-4's Inverse S orbit, fast at both ends and slow in the middle, is the hinge for cutting
shots together. Every C shot starts and ends on exactly that whip (the same speed, the same way round, the same height,
lens and framing), so the end of any one cuts into the start of any other on the whip, and each one loops the same way.
What happens in between is different in every shot. 32 at 90 frames in eight batches, 16 at 180 frames in four.
The camera states come from cutcore.py and the shots are described as data in cuts_spec.py.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from .shotlab import K, LOG
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11b as R11B
from . import cutcore as CC
from . import cuts_spec as CS

ROUND = 11
SHOTS = {}

HANDLE_REC = ('Start and end: O2b-4\'s whip, 14 deg/frame on the first and last frame, decaying over about ten frames; '
              '-90 deg on frame 1, +90 deg on the last frame; 24 mm at O2b-4\'s distance')


def shot(sid, title, machine, base, note, family='C', props=(), mb_pos='START', kind='new', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


def build(M, spec):
    """Key the free camera on every frame from the spec; returns the O2b-4 distance used and the state info."""
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n = spec['n']
    if 'setups' in spec:
        state, info = CC.make_setups_state(spec['setups'], n, d0, T0, h0, M.poi)
        cuts = info['cuts']
    else:
        state, info = CC.make_state(spec, n, d0, T0, h0, M.poi)
        cuts = []
    r = R10.free_rig(M, 24.0)

    def st(f):
        pos, look, roll, lens = state(f)
        return Vector(pos), Vector(look), roll, lens
    R11B.key_free_frames(r, n, st, cuts=cuts)
    return d0, info, h0


def _register(spec):
    @shot(spec['id'], spec['title'], spec['machine'], None, spec['note'], frames=spec['n'], batch=spec['batch'])
    def fn(M):
        d0, info, h0 = build(M, spec)
        n = spec['n']
        tail = 'Like every C shot, it starts and ends on O2b-4\'s whip, so it cuts into the start of any of the others, and into itself as a loop.'
        if 'setups' in spec:
            k = len(spec['setups'])
            tail = f'{k} set-ups cut whip into whip inside the shot; the first starts and the last ends on O2b-4\'s whip, so it also cuts into any other C shot.'
        rec = [HANDLE_REC] + list(spec.get('rec', [])) + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES)
    return fn


for _s in CS.SPECS:
    _register(_s)

ORDER = [s['id'] for s in CS.SPECS]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
