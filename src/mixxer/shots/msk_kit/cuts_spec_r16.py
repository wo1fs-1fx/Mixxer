"""
cuts_spec_r16.py - round 16, the last round: lights on the beat at 120, 240 and 60 bpm from lights the camera can't see.

No floor lamps and no spot lights. Every light is a soft panel (an area light: it never shows in the render) high above
the machine and outside its footprint, aimed in at it, so all the camera sees is the light landing on the machine and
the floor. Six ideas at each tempo (shots_r16c.py builds them):

- flash: the whole hidden ring flashes on every beat (M120-12 moved up top, as asked);
- chase: the light above the side the camera lands on flickers on (the kept chases M120-13, M240-31, M60-12, from above);
- tubes: hidden fluorescent tubes in rows above flicker on (the kept M120-14, M240-32, M60-13, without the spots);
- halo: the light behind the machine, opposite the camera, fires on every beat, outlining it;
- drums: the camera's side hits on beats 1 and 3 (kick), the light behind cracks on 2 and 4 (snare), a tick on every 8th;
- sides: the light swaps from the left of the frame to the right on every beat (ping-pong lights).

Camera moves and cuts only, no screen pumps.
"""
from . import cuts_spec_r15 as CS15
from .cuts_spec_r13 import STD, SIDE_HI, TOP, FLOOR, HIGH34, LONG, DUTCH, DUTCH2, CLOSE, WIDE
from .cuts_spec_r14 import HERO, OVER
from .cuts_spec_r15 import pingpong, MIX, LOW, FLAT

K, J, S = 'KX033', 'JLG450AJ', 'SCL1000'
PUMP_NOTE = CS15.PUMP_NOTE
LIGHT_KEEP = CS15.LIGHT_KEEP

CAM_KEYS = ('setups', 'kind', 'period', 'laps', 'snap', 'snap_w', 'h', 'lens', 'k')


def cam_of(sid):
    """The camera of a round-15 light shot, to put the new lights on a camera you kept."""
    sp = [s for s in CS15.LIGHTS + CS15.PINGPONG if s['id'] == sid][0]
    return {k: sp[k] for k in CAM_KEYS if k in sp}


def loop_cam(sid):
    """A round-15 seamless C loop's camera (C15-10)."""
    sp = [s for s in CS15.LOOPS if s['id'] == sid][0]
    keep = ('edge', 'wmid', 'snaps', 'h', 'd', 'lens', 'wave', 'loop_turns')
    return dict(loop={k: sp[k] for k in keep}, loop_rec=sp['rec'])


LGROUPS = [
    ('H120', '120 bpm, Hidden Lights', 120, 'Lights on the beat at 120 from lights the camera can\'t see: soft panels high above the machine and outside the frame. The flash and chase from above, hidden tubes flickering, a halo behind the machine, lights playing kick and snare over C15-10\'s loop, and lights ping-ponging across the frame.'),
    ('H240', '240 bpm, Hidden Lights', 240, 'The six at 240, a beat every 6 frames: the flash strobes, the chase races, the tubes flicker over ping-pong cuts, and the halo, the kick and snare and the ping-pong lights ride the ping-pong cuts you kept (the pendulum, the see-saw, the low one).'),
    ('H60', '60 bpm, Hidden Lights', 60, 'The six at 60, a beat every second: every flash and flicker has room to glow and fade, the chase and the halo whip 70 deg a beat, and the kick and snare and the ping-pong lights play over ping-pong cuts a beat long.'),
]


def _l(sid, title, machine, bpm, batch, note, cam, lights, rec, base=None):
    d = dict(id=sid, title=title, machine=machine, n=192, bpm=bpm, batch=batch, status='iteration' if base else 'new',
             note=note, lights=lights, rec=rec)
    if base:
        d['base'] = base
    d.update(cam)
    return d


PP192 = [24] + [12] * 14                # a bar, then fourteen half bars at 240 (15 set-ups, odd, so it whips out forward)
PP60 = [48] + [24] * 6                  # beats 1-2, then a set-up a beat at 60 (7 set-ups)
PP120 = [48] + [24] * 6                 # a bar... at 120 a half bar each (7 set-ups)

LIGHTS = [
    # ---------------------------------------------------------------- 120 bpm: beat 12 f, bar 48 f
    _l('M120-16', '120, Flash From Above', K, 120, 'H120',
       'M120-12 with the lights up top: a ring of hidden soft lights high above the excavator flashes on every beat, brightest on the downbeat, and the camera cuts on every bar.',
       cam_of('M120-12'), dict(kind='flash'),
       ['Full on each downbeat, 60 % on beats 2-4, fading over about 4 frames', 'Cuts on f49, f97, f145 (every bar)'], base='M120-12'),
    _l('M120-17', '120, Chase From Above', S, 120, 'H120',
       'M120-13\'s chase from above: the camera snaps 40 deg round the loader on every beat while the hidden lights above flicker on one a beat, stepping round the other way, so the light and the loader\'s shadow swing round it on every beat.',
       cam_of('M120-13'), dict(kind='chase'),
       ['Snap orbit as M120-13: 40 deg on every beat, two laps; loops', 'On each beat the next hidden light round the ring flickers on (on, off, on, off, on) and fades over a beat and a half: one lap of sixteen lights in the shot, starting on the camera\'s side and going round against it'], base='M120-13'),
    _l('M120-18', '120, Tubes From Above', J, 120, 'H120',
       'M120-14 without the spots: rows of hidden fluorescent tubes above the lift flicker on with every beat, a few at a time and all of them on the downbeat. You only see them in the light on the lift and their streaks in its paint.',
       cam_of('M120-14'), dict(kind='tubes'),
       ['On each beat about a third of the tubes flicker on (on, off, on, off, on in 5 frames) and fade over the beat; all of them on the downbeat', 'A whip cut on every beat as M120-14'], base='M120-14'),
    _l('M120-19', '120, Halo Chase', K, 120, 'H120',
       'The camera snaps 40 deg round the excavator on every beat and the hidden light behind it, opposite the camera, fires: on every beat the excavator is outlined against a glow on the floor behind it.',
       dict(kind='snaporbit', period=12, laps=2, snap=40.0, snap_w=1.0, h=1.2, lens=24.0), dict(kind='halo'),
       ['Snap orbit: 40 deg on every beat, two laps; loops', 'On each beat the hidden light opposite the camera (and a little of its neighbours) flicks on and fades over the beat']),
    _l('M120-20', '120, Kick and Snare Lights, Loop', S, 120, 'H120',
       'C15-10\'s loop with the lights playing a drum beat: the hidden lights on the camera\'s side hit on beats 1 and 3 like a kick, the ones behind the loader crack on 2 and 4 like a snare, and a tick on every 8th like hats.',
       loop_cam('C15-10'), dict(kind='drums', hats=True),
       ['Kick: the hidden lights facing the camera\'s side, full on beats 1 and 3, fading over about 5 frames', 'Snare: the lights behind the loader, full on beats 2 and 4, fading over about 4 frames', 'Hats: every hidden light at 25 % on the 8ths between'], base='C15-10'),
    _l('M120-21', '120, Ping-Pong Lights', J, 120, 'H120',
       'Hidden lights bounce from one side of the frame to the other on every beat, left on 1 and 3, right on 2 and 4, while the camera ping-pongs round the lift with a cut every half bar.',
       dict(setups=pingpong(PP120, [HIGH34, FLOOR, OVER, HERO, SIDE_HI, CLOSE])), dict(kind='sides'),
       ['On beats 1 and 3 the hidden lights on the left of the frame flick on, on 2 and 4 the ones on the right, each fading over the beat', 'Ping-pong cuts on f49, then every 24 frames (beats 1 and 3)']),
    # ---------------------------------------------------------------- 240 bpm: beat 6 f, bar 24 f
    _l('M240-34', '240, Flash From Above', S, 240, 'H240',
       'M240-30 with the lights up top: the hidden ring above the loader strobes on every beat, brightest on each downbeat, with a cut every bar.',
       cam_of('M240-30'), dict(kind='flash'),
       ['Full on the downbeats, 60 % on the other beats (every 6 frames), fading over 2 frames', 'Cuts every 24 frames (every bar)'], base='M240-30'),
    _l('M240-35', '240, Chase From Above', J, 240, 'H240',
       'M240-31\'s racing chase from above: the camera snaps 30 deg round the lift on every beat while the hidden lights above flicker on one a beat the other way round, two laps of light against three of camera.',
       cam_of('M240-31'), dict(kind='chase'),
       ['30 deg snaps on every beat (every 6 frames), three laps; loops', 'Each beat the next hidden light round the ring flickers on and fades over a beat and a half: two laps of sixteen lights, against the camera'], base='M240-31'),
    _l('M240-36', '240, Tubes From Above, Ping-Pong', K, 240, 'H240',
       'M240-32 without the spots: hidden tubes above the excavator flicker on every beat over the ping-pong cuts, all of them on the downbeat.',
       cam_of('M240-32'), dict(kind='tubes'),
       ['About a third of the tubes flicker on each beat, all of them on the downbeat', 'Ping-pong cuts every 12 frames as M240-32'], base='M240-32'),
    _l('M240-37', '240, Halo, Pendulum', S, 240, 'H240',
       'M240-17\'s pendulum (the picture tilting the way each whip goes) with the hidden backlight firing on every beat, so the loader\'s outline pulses as the picture swings.',
       dict(setups=pingpong(PP192, FLAT, roll=16.0)), dict(kind='halo'),
       ['On each beat the hidden light opposite the camera flicks on and fades over the beat', 'Ping-pong cuts every 12 frames, each set-up rolled 16 deg toward its whip']),
    _l('M240-38', '240, Kick and Snare Lights, See-Saw', K, 240, 'H240',
       'M240-18\'s see-saw (high one way, low the other) with drum-beat lights: the hidden lights on the camera\'s side hit on 1 and 3, the ones behind the excavator crack on 2 and 4.',
       dict(setups=pingpong(PP192, MIX, plus=[OVER, HIGH34, TOP, DUTCH2], minus=[FLOOR, HERO, DUTCH])), dict(kind='drums', hats=False),
       ['Kick: the lights facing the camera\'s side on beats 1 and 3; snare: the lights behind on 2 and 4; each fading over 2 frames', 'Ping-pong cuts every 12 frames, forward set-ups high, the ones back at the floor']),
    _l('M240-39', '240, Ping-Pong Lights, Low', J, 240, 'H240',
       'M240-12\'s low ping-pong round the lift, with the hidden light swapping from the left of the frame to the right on every beat.',
       dict(setups=pingpong(PP192, LOW)), dict(kind='sides'),
       ['Left of the frame on beats 1 and 3, right on 2 and 4 (every 6 frames), each fading over the beat', 'Ping-pong cuts every 12 frames; floor, low hero, close and Dutch set-ups']),
    # ---------------------------------------------------------------- 60 bpm: beat 24 f, bar 96 f
    _l('M60-15', '60, Flash From Above', J, 60, 'H60',
       'The hidden ring above the lift flashes on every beat and fades across the second, brightest on the downbeat, with a whip cut on every beat.',
       dict(setups=[(24, STD), (24, FLOOR), (24, HIGH34), (24, DUTCH), (24, HERO), (24, OVER), (24, CLOSE), (24, STD)]), dict(kind='flash'),
       ['Full on the downbeats, 60 % on beats 2-4, fading over about 8 frames', 'A whip cut on every beat']),
    _l('M60-16', '60, Chase From Above', K, 60, 'H60',
       'M60-12\'s chase from above: a 70 deg whip round the excavator on every beat while a hidden light above flickers on and glows for the beat, a quarter turn on round the other way each time, so the light swings across the excavator.',
       cam_of('M60-12'), dict(kind='chase'),
       ['70 deg whips on every beat (every 24 frames), two laps; loops', 'Each beat a hidden light 45 deg on round the ring (against the camera) flickers on and fades over a beat and a half: one lap in the shot'], base='M60-12'),
    _l('M60-17', '60, Tubes From Above', S, 60, 'H60',
       'M60-13 without the spots: hidden tubes above the loader flicker on with every beat and cut, and hang on a little before they fade.',
       cam_of('M60-13'), dict(kind='tubes'),
       ['About a third of the tubes flicker on each beat, all of them on the downbeats', 'A whip cut on every beat as M60-13'], base='M60-13'),
    _l('M60-18', '60, Halo Chase', S, 60, 'H60',
       'A 70 deg whip round the loader on every beat and the hidden backlight opposite the camera fires: the loader\'s outline glows up once a second.',
       dict(kind='snaporbit', period=24, laps=2, snap=70.0, snap_w=1.3, h=0.9, lens=24.0), dict(kind='halo'),
       ['70 deg whips on every beat, two laps; loops', 'Each beat the hidden light opposite the camera flicks on and fades over the beat']),
    _l('M60-19', '60, Kick and Snare Lights, Ping-Pong', K, 60, 'H60',
       'Ping-pong cuts round the excavator a beat long, with drum-beat lights: the camera\'s side on 1 and 3, the light behind on 2 and 4, and a tick on every 8th.',
       dict(setups=pingpong(PP60, MIX)), dict(kind='drums', hats=True),
       ['Kick: the lights facing the camera\'s side on beats 1 and 3, fading over about 10 frames; snare: the lights behind on 2 and 4, fading over about 7; hats: every light at 25 % on the 8ths', 'Ping-pong cuts on f49, then on every beat']),
    _l('M60-20', '60, Ping-Pong Lights, Low', J, 60, 'H60',
       'Ping-pong cuts round the lift kept low, a beat each, with the hidden light swapping sides of the frame on every beat.',
       dict(setups=pingpong(PP60, LOW)), dict(kind='sides'),
       ['Left of the frame on beats 1 and 3, right on 2 and 4, a full second each, fading over the beat', 'Ping-pong cuts on f49, then on every beat; floor, low hero, close and Dutch set-ups']),
]

BEATS = LIGHTS
SPECS = []

assert len({s['id'] for s in BEATS}) == len(BEATS)
for _b in BEATS:
    if _b.get('kind') not in ('orbit', 'snaporbit') and 'loop' not in _b:
        assert sum(nf for nf, _ in _b['setups']) == _b['n'], _b['id']
        if _b['bpm']:
            bl = 1440 // _b['bpm']
            a = 1
            for nf, _ in _b['setups']:
                assert (a - 1) % bl == 0, (_b['id'], a)
                a += nf
