"""
shots_r15c.py - round 15 beat shots (data in cuts_spec_r15.py): the ping-pong cut shots at 180 and 270 frames, C15-8
and C15-9 as seamless loops, and the lights on the beat at 120, 240 and 60 bpm.

Every shot carries the beat grid as timeline markers ('1.1' = bar 1, beat 1). The light shots keep the review stage on
dimly (so the machine reads between flashes) and key every lamp's energy frame by frame (Constant), so each flash and
flicker lands exactly on its beat frame.
"""
import math
import random
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import shots_r5 as R5
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11b as R11B
from . import shots_r12 as R12
from . import shots_r13 as R13
from . import shots_r14c as R14C
from . import cutcore as CC
from . import beatcore as BC
from . import cuts_spec_r15 as CS

ROUND = 15
SHOTS = {}


def _shot(sid, title, machine, base, note, family='C', mb_pos='START', kind='iteration', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=(), mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# ------------------------------------------------------------------------------------------------ lights on the beat
WARM = (1.0, 0.86, 0.7)
WHITE = R13.WARE_WHITE
FLICK = [0.55, 0.05, 0.9, 0.12, 1.0]                 # a fluorescent tube starting: on, off, on, off, on (one value a frame)
LAMP_E = 170.0                                        # a floor lamp at full (A18b's lamps burn at 140 W)
LAMP_K = {'K': 1.0, 'S': 0.6, 'J': 1.0}                # the loader's lamps sit close to it and to the camera: dimmer
TRUSS_E = {'K': 2200.0, 'S': 1300.0, 'J': 2000.0}
WARE_E = {'K': 8000.0, 'S': 4200.0, 'J': 7000.0}    # the loader is small and the camera close: less, or the floor washes white
KIND = {'KX033': 'K', 'SCL1000': 'S', 'JLG450AJ': 'J', 'E400AJPN': 'J'}


def light_stage():
    """Dark world, the review stage at the round-12 'dim keep' levels, and a satin floor that shows the lamp pools."""
    R12.keep_stage(CS.LIGHT_KEEP)
    R5.floor_finish(roughness=0.7, specular=0.3)


def lamp_ring(M, count):
    """Light-only floor lamps on an oval round the machine (its length + 2 m by its width + 2.4 m), the first one on the
    side the camera starts from (-90 deg), going round the way the camera travels."""
    a, b = M.length / 2.0 + 1.0, M.width / 2.0 + 1.2
    out = []
    for i in range(count):
        th = math.radians(-90.0 + 360.0 * i / count)
        out.append((a * math.cos(th), b * math.sin(th), 0.12))
    return out


def lamp(M, name, p, color=WARM):
    L = R7.point_light(name, (0, 0, 0), None, 0.0, radius=0.1, color=color)
    L.location = M.to_world(p)
    return L


def key_levels(datablock, levels, E):
    """Per-frame energy (Constant keys): levels is a list of (frame, 0..1)."""
    SL.anim(datablock, 'energy', 0, [SL.K(f, E * v, interp='CONSTANT') for f, v in levels], deg=False)


def beats_of(bpm, n):
    bl = BC.beat_len(bpm)
    return bl, [(k, 1.0 + k * bl) for k in range(int(round(n / bl)))]


def flash_levels(n, bpm, idle=0.03, accent=1.0, other=0.6, tau_k=0.33):
    bl, bs = beats_of(bpm, n)
    tau = tau_k * bl
    out = []
    for f in range(1, n + 2):
        v = idle
        for k, b in bs:
            if b <= f:
                v = max(v, (accent if k % 4 == 0 else other) * math.exp(-(f - b) / tau))
        out.append((f, v))
    return out


def flicker_env(f, b, hold, fade):
    """A light flickering on at frame b (FLICK), holding `hold` frames after the flicker, then fading (exp, `fade`)."""
    i = int(round(f - b))
    if i < 0:
        return 0.0
    if i < len(FLICK):
        return FLICK[i]
    t = i - len(FLICK) - hold
    return 1.0 if t < 0 else math.exp(-t / fade)


def light_flash(M, spec, n):
    pts = lamp_ring(M, spec['lights'].get('count', 14 if KIND[spec['machine']] == 'J' else 12))
    lev = flash_levels(n, spec['bpm'])
    for i, p in enumerate(pts):
        L = lamp(M, f'L_Beat{i}', p)
        key_levels(L.data, lev, LAMP_E * LAMP_K[KIND[spec['machine']]])
    bl, bs = beats_of(spec['bpm'], n)
    return [[b, 'light'] for k, b in bs], len(pts)


def light_chase(M, spec, n, az):
    """One lamp a beat: on each beat the lamp nearest where the camera lands flickers on and fades over a beat and a
    half behind it; the pattern wraps round the loop (the snap orbits loop)."""
    pts = lamp_ring(M, spec['lights'].get('count', 14 if KIND[spec['machine']] == 'J' else 12))
    bl, bs = beats_of(spec['bpm'], n)
    angs = [math.degrees(math.atan2(p[1], p[0])) for p in pts]
    pick = {}
    for k, b in bs:
        a = az(min(n, b + 0.25 * bl))
        i = min(range(len(pts)), key=lambda j: abs(((angs[j] - a) + 180.0) % 360.0 - 180.0))
        pick.setdefault(i, []).append(b)
    hold, fade = max(0, int(round(0.3 * bl)) - 1), 0.75 * bl
    for i, p in enumerate(pts):
        L = lamp(M, f'L_Chase{i}', p)
        hits = [b + s for b in pick.get(i, []) for s in (-n, 0, n)]
        lev = [(f, max([0.0] + [flicker_env(f, b, hold, fade) for b in hits])) for f in range(1, n + 2)]
        key_levels(L.data, lev, LAMP_E * LAMP_K[KIND[spec['machine']]])
    return [[b, 'light'] for k, b in bs], len(pts)


def light_flicker(M, spec, n):
    """The ring of lights above (round 12's truss), white: on every beat about a third of them flicker on and fade
    over the beat; on every downbeat all of them."""
    kd = KIND[spec['machine']]
    spots = R12.truss(kd)
    aim = R12.truss_aim(kd)
    E = TRUSS_E[kd]
    bl, bs = beats_of(spec['bpm'], n)
    hold, fade = 0, 0.45 * bl
    for i, sp in enumerate(spots):
        x, y, h = sp[:3]
        L, c = R12.overhead_beam(M, f'L_Flick{i}', x, y, h, sp[3] if len(sp) > 3 else 40.0, E, color=WHITE, vis=0.6, blend=0.75, aim=aim(x, y))
        mine = [b for k, b in bs if k % 4 == 0 or random.Random(131 * k + 17 * i + 7).random() < 0.34]
        lev = [(f, max([0.0] + [flicker_env(f, b, hold, fade) for b in mine])) for f in range(1, n + 2)]
        R12.key_beam(L, c, lev, E, WHITE, interp='CONSTANT')
    return [[b, 'light'] for k, b in bs], len(spots)


def light_on(M, spec, n):
    """The floor lamps flicker on in turn on the beat and stay on (A18b's ring, on the beat); a warehouse light (or
    two) clunks on with the cut."""
    lt = spec['lights']
    kd = KIND[spec['machine']]
    count = lt.get('count', 14 if kd == 'J' else 12)
    pts = lamp_ring(M, count)
    bl, bs = beats_of(spec['bpm'], n)
    per = lt['per_beat']
    hits = []
    for i, p in enumerate(pts):
        beat = int(i // per) if per >= 1 else int(round(i / per))
        f_on = 1.0 + beat * bl
        lev = [(f, flicker_env(f, f_on, 10 * n, 1.0)) for f in range(1, n + 2)]
        key_levels(lamp(M, f'L_On{i}', p).data, lev, LAMP_E * 0.85 * LAMP_K[kd])
        hits.append([f_on, 'light'])
    spots = [(0.4, 0.4)] if len(lt['ware']) == 1 else [(-0.25 * M.length, 0.2), (0.25 * M.length, -0.2)]
    for (x, y), f_on in zip(spots, lt['ware']):
        R13.warehouse_light(M, f'L_Ware{f_on}', x, y, int(f_on), energy=WARE_E[kd] / (1.0 if len(lt['ware']) == 1 else 1.4))
        hits.append([f_on, 'ware'])
    return sorted({(h[0], h[1]) for h in hits}), count


LIGHT_REC = {
    'flash': 'Light-only floor lamps (warm, 12 cm off the floor) on an oval round the machine, keyed every frame',
    'chase': 'Light-only floor lamps on an oval round the machine; each flickers on (on, off, on, off, on) when the camera lands by it',
    'flicker': 'White lights above on a ring, aimed in at the machine, each with a faint see-through cone; fluorescent flicker on, fading over the beat',
    'lightson': 'Light-only floor lamps flickering on in turn and staying on; a warehouse light (a 100 deg white spot 7.2 m up) clunking on with the cut',
}
KEEP_REC = 'The review stage left on dimly (top light 25 %, rims 30 %) so the machine reads between the flashes; dark world'


# ------------------------------------------------------------------------------------------------ the camera
def build_beats(M, spec):
    """The beat camera (cut set-ups, or an orbit that whips or snaps on the beat); returns the azimuth per frame too."""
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
        info = dict(cuts=[], az0s=[], jump=None, dirs=[1], hits=[[1 + per * k, 'whip' if kind == 'orbit' else 'snap'] for k in range(int(round(n / per)))])
        az = azf
    else:
        state, info = BC.make_beat_state(spec['setups'], n, d0, T0, h0, M.poi, bpm, [], k=spec.get('k'))

        def st(f):
            pos, look, roll, lens = state(f)
            return Vector(pos), Vector(look), roll, lens
        R11B.key_free_frames(r, n, st, cuts=info['cuts'])
        info = dict(info, hits=[[fr, 'snap'] for fr in info['snaps']])
        az = lambda f: math.degrees(math.atan2(state(f)[0][1], state(f)[0][0]))
    R14C.add_markers(bpm, n)
    return d0, info, h0, az


def _register_beat(spec):
    status = spec.get('status', 'iteration' if spec.get('base') else 'new')

    @_shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], family='M', frames=spec['n'], batch=spec['batch'], kind=status)
    def fn(M):
        lights = spec.get('lights')
        if lights:
            light_stage()
        d0, info, h0, az = build_beats(M, spec)
        n, bpm = spec['n'], spec['bpm']
        bl = BC.beat_len(bpm)
        grid = f'{bpm} bpm at 24 fps: a beat every {bl:g} frames, a 4/4 bar every {4 * bl:g}; {n} frames = {n / (4 * bl):g} bars, starting on the downbeat'
        hits = list(info.get('hits', []))
        rec_l = []
        if lights:
            k = lights['kind']
            if k == 'flash':
                lh, cnt = light_flash(M, spec, n)
            elif k == 'chase':
                lh, cnt = light_chase(M, spec, n, az)
            elif k == 'flicker':
                lh, cnt = light_flicker(M, spec, n)
            else:
                lh, cnt = light_on(M, spec, n)
            hits += [list(h) for h in lh]
            rec_l = [LIGHT_REC[k], KEEP_REC]
        if spec.get('kind') in ('orbit', 'snaporbit'):
            tail = 'It loops: frame 1 follows the last frame on the beat. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).'
        else:
            cuts = ', '.join(f'f{c}' for c in info['cuts'])
            dirs = info.get('dirs', [1])
            if all(d > 0 for d in dirs):
                way = 'always forward round the orbit'
            elif dirs == [1 if i % 2 == 0 else -1 for i in range(len(dirs))]:
                way = 'the whip direction flipping at every cut'
            else:
                way = 'the whip direction flipping every second cut'
            tail = (f'Every cut lands on a beat frame ({cuts}), each whip into whip at the C shots\' speed, {way} '
                    f'(about {info["jump"]:.0f} deg on from where the last set-up ended); it starts and ends on O2b-4\'s whip like '
                    'every C shot. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).')
        rec = [grid] + list(spec.get('rec', [])) + rec_l + [CS.PUMP_NOTE, f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES, bpm=bpm,
                    cuts=info.get('cuts', []), hits=sorted(hits, key=lambda h: h[0]))
    return fn


def _register_loop(spec):
    @_shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], frames=spec['n'], batch=spec.get('batch'))
    def fn(M):
        d0, info, h0 = R14C.build(M, spec)
        n = spec['n']
        tail = (f'Seamless: {info["sweep"]:.0f} deg in all, so the last frame steps into frame 1 (three turns on) at whip speed, '
                'and the whip at the loop point lands on the downbeat; it still starts and ends on O2b-4\'s whip, so it also cuts into any C shot.')
        rec = [R14C.HANDLE_REC] + list(spec.get('rec', [])) + [f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES, bpm=spec['bpm'], cuts=[],
                    hits=[[s[0], 'snap'] for s in spec.get('snaps', [])])
    return fn


for _s in CS.BEATS:
    _register_beat(_s)
for _s in CS.SPECS:
    _register_loop(_s)

ORDER = [s['id'] for s in CS.BEATS] + [s['id'] for s in CS.SPECS]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
