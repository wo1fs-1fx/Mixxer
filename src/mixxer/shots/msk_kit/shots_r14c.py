"""
shots_r14c.py - round 14 cut shots (described as data in cuts_spec_r14.py): the M shots cut on a 4/4 beat at 120, 240
and 60 bpm with no screen pumps (camera moves and cuts only), and C15-7 locked to a 120 bpm beat.

Every shot starts and ends on O2b-4's whip like the C shots and carries the beat grid as timeline markers ('1.1' = bar 1,
beat 1), so in Blender the cuts and snaps line up with the markers.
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
from . import cuts_spec_r14 as CS

ROUND = 14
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


def add_markers(bpm, n):
    sc = bpy.context.scene
    for name, fr in BC.markers(bpm, n):
        sc.timeline_markers.new(name, frame=fr)


# ------------------------------------------------------------------------------------------------------ C15 on the beat
def make_state4(spec, n, d0, T0, h0, poi):
    """cutcore.make_state plus 'snaps' [(frame, deg[, width])] (smooth steps round the orbit on a steady middle speed)
    and 'wave' dict(tz, h, cycles or period [, phase]): the aim rocks up and down from the first frame to the last,
    through the whips, with the camera height moving against it. With 'period' (frames) the wave runs on the beat
    grid: sin(2 pi (f - 1) / period), level on frame 1 and every half period after it."""
    sp = {k: v for k, v in spec.items() if k not in ('snaps', 'wave')}
    base, info = CC.make_state(sp, n, d0, T0, h0, poi)
    snaps = spec.get('snaps', [])
    wave = spec.get('wave')
    wmid = info['wmid']

    def wv(f):
        if 'period' in wave:
            return math.sin(2 * math.pi * (f - 1) / wave['period'] + wave.get('phase', 0.0))
        s = (f - 1) / float(n - 1)
        return math.sin(2 * math.pi * wave['cycles'] * s)

    def state(f):
        pos, look, roll, lens = base(f)
        pos, tg = Vector(pos), Vector(pos) + Vector(look)
        if snaps:
            az = CC.handle_az2(f, n, wmid) + sum(BC.snaps(f, [s[0]], s[1], s[2] if len(s) > 2 else 1.3) for s in snaps)
            r = math.hypot(pos.x, pos.y)
            a = math.radians(az)
            pos = Vector((r * math.cos(a), r * math.sin(a), pos.z))
        if wave:
            w = wv(f)
            tg = Vector((tg.x, tg.y, tg.z + wave['tz'] * w))
            pos = Vector((pos.x, pos.y, max(0.12, pos.z - wave['h'] * w)))
        return tuple(pos), tuple(tg - pos), roll, lens
    if snaps:
        info = dict(info, sweep=CC.handle_az2(n, n, wmid) - CC.handle_az2(1, n, wmid) + sum(s[1] for s in snaps))
    return state, info


def build(M, spec):
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n = spec['n']
    state, info = make_state4(spec, n, d0, T0, h0, M.poi)
    r = R10.free_rig(M, 24.0)

    def st(f):
        pos, look, roll, lens = state(f)
        return Vector(pos), Vector(look), roll, lens
    R11B.key_free_frames(r, n, st, cuts=[])
    if spec.get('bpm'):
        add_markers(spec['bpm'], n)
    return d0, info, h0


def _register(spec):
    @shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], frames=spec['n'], batch=spec.get('batch'))
    def fn(M):
        d0, info, h0 = build(M, spec)
        n = spec['n']
        end = (CC.TH0 + info['sweep']) % 360.0
        tail = (f'Like every C shot, it starts and ends on O2b-4\'s whip ({info["sweep"]:.0f} deg in all, landing on +{end:.0f} deg), '
                'so it cuts into the start of any of the others.')
        rec = [HANDLE_REC] + list(spec.get('rec', [])) + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        out = dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES)
        if spec.get('bpm'):
            out.update(bpm=spec['bpm'], cuts=[], hits=[[s[0], 'snap'] for s in spec.get('snaps', [])])
        return out
    return fn


# ------------------------------------------------------------------------------------------------------ M: music
def build_beats(M, spec):
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n, bpm = spec['n'], spec['bpm']
    r = R10.free_rig(M, 24.0)
    kind = spec.get('kind')
    if kind in ('orbit', 'snaporbit'):
        h = spec.get('h') or h0
        lens = spec.get('lens', 24.0)
        if kind == 'orbit':
            azf = lambda f: BC.beat_orbit_az(f, n, spec['period'], spec['laps'], spec['a'])
        else:
            azf = lambda f: BC.snap_orbit_az(f, n, spec['period'], spec['laps'], spec['snap'], spec.get('snap_w', 1.3))

        def st(f):
            az = math.radians(azf(f))
            pos = Vector((d0 * math.cos(az), d0 * math.sin(az), h))
            return pos, Vector(T0) - pos, 0.0, lens
        R11B.key_free_frames(r, n, st, cuts=[])
        per = spec['period']
        info = dict(cuts=[], az0s=[], jump=None, hits=[[1 + per * k, 'whip' if kind == 'orbit' else 'snap'] for k in range(int(round(n / per)))])
    else:
        state, info = BC.make_beat_state(spec['setups'], n, d0, T0, h0, M.poi, bpm, [])

        def st(f):
            pos, look, roll, lens = state(f)
            return Vector(pos), Vector(look), roll, lens
        R11B.key_free_frames(r, n, st, cuts=info['cuts'])
        info = dict(info, hits=[[fr, 'snap'] for fr in info['snaps']])
    add_markers(bpm, n)
    return d0, info, h0


def _register_beat(spec):
    status = spec.get('status', 'iteration' if spec.get('base') else 'new')

    @shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], family='M', frames=spec['n'], batch=spec['batch'], kind=status)
    def fn(M):
        d0, info, h0 = build_beats(M, spec)
        n, bpm = spec['n'], spec['bpm']
        bl = BC.beat_len(bpm)
        grid = f'{bpm} bpm at 24 fps: a beat every {bl:g} frames, a 4/4 bar every {4 * bl:g}; {n} frames = {n / (4 * bl):g} bars, starting on the downbeat'
        if spec.get('kind') in ('orbit', 'snaporbit'):
            tail = 'It loops: frame 1 follows the last frame on the beat. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).'
        else:
            cuts = ', '.join(f'f{c}' for c in info['cuts'])
            way = ('always forward round the orbit' if all(d > 0 for d in info['dirs'])
                   else 'the whip direction flipping at every cut')
            tail = (f'Every cut lands on a beat frame ({cuts}), each whip into whip at the C shots\' speed, {way} '
                    f'(about {info["jump"]:.0f} deg on from where the last set-up ended), so nothing repeats; it starts and ends on O2b-4\'s whip like '
                    'every C shot. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).')
        rec = [grid] + list(spec.get('rec', [])) + [CS.PUMP_NOTE, f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES, bpm=bpm,
                    cuts=info.get('cuts', []), hits=info.get('hits', []))
    return fn


for _s in CS.SPECS:
    _register(_s)
for _s in CS.BEATS:
    _register_beat(_s)

ORDER = [s['id'] for s in CS.BEATS] + [s['id'] for s in CS.SPECS]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
