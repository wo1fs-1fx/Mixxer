"""
shots_r13c.py - round 13 cut shots (described as data in cuts_spec_r13.py): the C iterations from your round-12 notes
and the M batches, cut and accented on a 4/4 beat at 60, 120 and 240 bpm (beatcore.py).

Every shot starts and ends on O2b-4's whip like the C shots. The M shots carry the beat grid as timeline markers
('1.1' = bar 1, beat 1), so in Blender the cuts and accents line up with the markers.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11b as R11B
from . import cutcore as CC
from . import beatcore as BC
from . import cuts_spec_r13 as CS

ROUND = 13
SHOTS = {}

HANDLE_REC = ('Start and end: O2b-4\'s whip, 14 deg/frame on the first and last frame, decaying over about ten frames; '
              '-90 deg on frame 1; 24 mm at O2b-4\'s distance')


def shot(sid, title, machine, base, note, family='C', props=(), mb_pos='START', kind='iteration', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


def make_state3(spec, n, d0, T0, h0, poi):
    """cutcore.make_state plus two round-13 options: 'snaps' [(frame, deg)] (smooth steps round the orbit on a steady
    middle speed, no pchip holds, so nothing stops between them) and 'wave' dict(cycles, tz, h) (the aim rocks up and
    down from the first frame to the last, through the whips, with the camera height moving against it)."""
    if 'snaps' not in spec and 'wave' not in spec:
        return CC.make_state(spec, n, d0, T0, h0, poi)
    sp = {k: v for k, v in spec.items() if k not in ('snaps', 'wave')}
    base, info = CC.make_state(sp, n, d0, T0, h0, poi)
    snaps = spec.get('snaps', [])
    wave = spec.get('wave')
    wmid = info['wmid']

    def state(f):
        pos, look, roll, lens = base(f)
        pos, tg = Vector(pos), Vector(pos) + Vector(look)
        if snaps:
            # replace the azimuth with the steady-middle whip plus the snaps (the base has no az tracks for these specs)
            az = math.radians(CC.handle_az2(f, n, wmid) + sum(BC.snaps(f, [fr], amt) for fr, amt in snaps))
            r = math.hypot(pos.x, pos.y)
            pos = Vector((r * math.cos(az), r * math.sin(az), pos.z))
        if wave:
            s = (f - 1) / float(n - 1)
            w = math.sin(2 * math.pi * wave['cycles'] * s)
            tg = Vector((tg.x, tg.y, tg.z + wave['tz'] * w))
            pos = Vector((pos.x, pos.y, max(0.12, pos.z - wave['h'] * w)))
        return tuple(pos), tuple(tg - pos), roll, lens
    if snaps:
        info = dict(info, sweep=CC.handle_az2(n, n, wmid) - CC.handle_az2(1, n, wmid) + sum(a for _, a in snaps))
    return state, info


def build(M, spec):
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n = spec['n']
    state, info = make_state3(spec, n, d0, T0, h0, M.poi)
    r = R10.free_rig(M, 24.0)

    def st(f):
        pos, look, roll, lens = state(f)
        return Vector(pos), Vector(look), roll, lens
    R11B.key_free_frames(r, n, st, cuts=[])
    return d0, info, h0


def _register(spec):
    @shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], frames=spec['n'], batch=spec.get('batch'))
    def fn(M):
        d0, info, h0 = build(M, spec)
        n = spec['n']
        if 'loop' in spec:
            tail = 'It starts and ends on O2b-4\'s whip like every C shot, and it is a seamless loop: frame 1 follows the last frame at whip speed.'
        else:
            tail = 'Like every C shot, it starts and ends on O2b-4\'s whip, so it cuts into the start of any of the others.'
        extra = []
        if any(k in spec for k in ('wmid', 'loop', 'steady')) and 'snaps' not in spec:
            extra.append(f'Middle: a steady {info["wmid"]:.1f} deg/frame orbit between the whips; {info["sweep"]:.0f} deg in all')
        rec = [HANDLE_REC] + list(spec.get('rec', [])) + extra + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES)
    return fn


# ------------------------------------------------------------------------------------------------------ M: music
def add_markers(bpm, n):
    sc = bpy.context.scene
    for name, fr in BC.markers(bpm, n):
        sc.timeline_markers.new(name, frame=fr)


def build_beats(M, spec):
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n, bpm = spec['n'], spec['bpm']
    r = R10.free_rig(M, 24.0)
    if spec.get('kind') == 'orbit':
        h = spec.get('h', h0) if spec.get('h') else h0
        lens0 = spec.get('lens', 24.0)
        acc = [(BC.beat_frame(bpm, b), amt, dec) for b, amt, dec in spec.get('punch', [])]

        def st(f):
            az = math.radians(BC.beat_orbit_az(f, n, spec['period'], spec['laps'], spec['a']))
            fm = ((f - 1) % n) + 1                               # the loop: accents repeat every n frames
            lens = lens0
            for fa, amt, dec in acc:
                lens *= 1.0 + amt * max(BC.pulse(fm, fa, dec), BC.pulse(fm + n, fa, dec), BC.pulse(fm - n, fa, dec))
            pos = Vector((d0 * math.cos(az), d0 * math.sin(az), h))
            return pos, Vector(T0) - pos, 0.0, lens
        R11B.key_free_frames(r, n, st, cuts=[])
        info = dict(cuts=[], az0s=[], jump=None)
    else:
        state, info = BC.make_beat_state(spec['setups'], n, d0, T0, h0, M.poi, bpm, spec.get('accents', []))

        def st(f):
            pos, look, roll, lens = state(f)
            return Vector(pos), Vector(look), roll, lens
        R11B.key_free_frames(r, n, st, cuts=info['cuts'])
    add_markers(bpm, n)
    return d0, info, h0


def _register_beat(spec):
    @shot(spec['id'], spec['title'], spec['machine'], None, spec['note'], family='M', frames=spec['n'], batch=spec['batch'], kind='new')
    def fn(M):
        d0, info, h0 = build_beats(M, spec)
        n, bpm = spec['n'], spec['bpm']
        bl = BC.beat_len(bpm)
        grid = f'{bpm} bpm at 24 fps: a beat every {bl:g} frames, a 4/4 bar every {4 * bl:g}; {n} frames = {n / (4 * bl):g} bars, starting on the downbeat'
        if spec.get('kind') == 'orbit':
            tail = 'It loops: frame 1 follows the last frame on the beat. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).'
        else:
            cuts = ', '.join(f'f{c}' for c in info['cuts'])
            tail = (f'Every cut lands on a beat frame ({cuts}), each whip into whip at the C shots\' speed and always forward round the orbit '
                    f'(about {info["jump"]:.0f} deg on from where the last set-up ended), so nothing repeats; it starts and ends on O2b-4\'s whip like '
                    'every C shot. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).')
        rec = [grid] + list(spec.get('rec', [])) + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES, bpm=bpm,
                    cuts=info.get('cuts', []))
    return fn


for _s in CS.SPECS:
    _register(_s)
for _s in CS.BEATS:
    _register_beat(_s)

ORDER = [s['id'] for s in CS.SPECS] + [s['id'] for s in CS.BEATS]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
