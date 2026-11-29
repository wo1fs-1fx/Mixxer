"""
shots_r12c.py - round 12, part c: iterations on the cut shots from your round-11 notes (described as data in
cuts_spec_r12.py), plus C25 and C27 re-rendered with the cut fix before they go into the catalog.

Built exactly like shots_r11c: every shot starts and ends on O2b-4's whip, so they all still cut into each other and
into the round-11 C shots. New in cutcore.py this round: steady middles (the whip settles onto a steady orbit instead of
nearly stopping), seamless loops (frame 1 follows the last frame at whip speed), a shorter pure-whip edge, end
overrides for fly-outs, and the set-up cut fix (the frame before a cut no longer smears toward the next set-up).
"""
from mathutils import Vector
from . import shotlab as SL
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11b as R11B
from . import cutcore as CC
from . import cuts_spec_r12 as CS

ROUND = 12
SHOTS = {}

HANDLE_REC = ('Start and end: O2b-4\'s whip, 14 deg/frame on the first and last frame, decaying over about ten frames; '
              '-90 deg on frame 1, +90 deg on the last frame; 24 mm at O2b-4\'s distance')


def shot(sid, title, machine, base, note, family='C', props=(), mb_pos='START', kind='iteration', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


def build(M, spec):
    """Key the free camera on every frame from the spec; returns the O2b-4 distance used, the state info and the height."""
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


def _register(spec, kind):
    @shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], frames=spec['n'], batch=spec.get('batch'), kind=kind)
    def fn(M):
        d0, info, h0 = build(M, spec)
        n = spec['n']
        if 'setups' in spec:
            k = len(spec['setups'])
            tail = f'{k} set-ups cut whip into whip inside the shot; the first starts and the last ends on O2b-4\'s whip, so it also cuts into any other C shot.'
        elif 'loop' in spec:
            tail = 'It starts and ends on O2b-4\'s whip like every C shot, and it is a seamless loop: frame 1 follows the last frame at whip speed.'
        else:
            tail = 'Like every C shot, it starts and ends on O2b-4\'s whip, so it cuts into the start of any of the others, and into itself as a loop.'
        extra = []
        if 'setups' not in spec and any(k in spec for k in ('wmid', 'loop', 'steady')):
            extra.append(f'Middle: a steady {info["wmid"]:.1f} deg/frame orbit between the whips')
        rec = [HANDLE_REC] + list(spec.get('rec', [])) + extra + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES)
    return fn


for _s in CS.SPECS:
    _register(_s, 'iteration')
for _s in CS.REFIX:
    _register(_s, 'refix')

ORDER = [s['id'] for s in CS.SPECS] + [s['id'] for s in CS.REFIX]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
