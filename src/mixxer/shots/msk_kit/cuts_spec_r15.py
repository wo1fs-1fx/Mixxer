"""
cuts_spec_r15.py - round 15 beat shots, as data (beatcore.py, shots_r15c.py):

- twenty ping-pong cut shots like M240-9 (every set-up whips the other way round from the one before), at 240 bpm:
  twelve at 180 frames (M240-10 to -21) and eight at 270 frames (M240-22 to -29);
- C15-8 and C15-9 as seamless loops on the 120 bpm beat (C15-10, C15-11);
- lights on the beat at 120, 240 and 60 bpm: a ring of floor lamps flashing on every beat, a chase that steps one lamp a
  beat as the camera snaps round, lights above flickering on the beat like fluorescent tubes, and the floor lamps coming
  on one by one on the beat until a warehouse light clunks on with the cut.

Camera moves and cuts only, no screen pumps, as in round 14.
"""
from . import cutcore as CC
from . import beatcore as BC
from .cuts_spec_r13 import STD, SIDE_HI, TOP, FLOOR, HIGH34, LONG, DUTCH, DUTCH2, CLOSE, WIDE
from .cuts_spec_r14 import HERO, OVER

K, J, S = 'KX033', 'JLG450AJ', 'SCL1000'
PUMP_NOTE = 'No screen pumps: the camera only cuts and moves on the beat.'

LOW = [FLOOR, HERO, CLOSE, DUTCH]
HIGH = [OVER, TOP, HIGH34, WIDE, SIDE_HI, DUTCH2]
MIX = [HIGH34, FLOOR, DUTCH, CLOSE, OVER, LONG, HERO, DUTCH2, SIDE_HI, TOP, WIDE]
FLAT = [dict(h=1.0), dict(h=1.6, d=0.9, lens=22.0), dict(h=0.7, d=0.75, lens=18.0), dict(h=2.2, d=1.0, lens=22.0, t=(0.0, 0.0, 0.4)),
        dict(h=1.2, d=1.3, lens=30.0), dict(h=0.5, d=0.85, lens=18.0, t=(0.0, 0.0, 0.7))]      # looks with no roll of their own


def _dirs(count, pattern):
    if pattern == 'alt':
        return [1 if i % 2 == 0 else -1 for i in range(count)]
    if pattern == 'pairs':                                    # ++ -- ++ -- ... and a last + so it still whips out the standard way
        d = [1 if (i // 2) % 2 == 0 else -1 for i in range(count)]
        d[-1] = 1
        return d
    raise ValueError(pattern)


def pingpong(nfs, looks, pattern='alt', roll=None, plus=None, minus=None):
    """Set-ups for a ping-pong cut shot: lengths nfs, looks cycled (or `plus` looks on the set-ups that whip the
    standard way and `minus` looks on the others), whip direction flipping by `pattern`; `roll` tilts the picture the
    way each set-up whips (a pendulum). The first and last set-ups whip the standard way on the standard look, so the
    shot still cuts into every C and M shot."""
    dirs = _dirs(len(nfs), pattern)
    assert dirs[0] == 1 and dirs[-1] == 1, dirs
    out, ip, im = [], 0, 0
    for i, (nf, dr) in enumerate(zip(nfs, dirs)):
        if i == 0 or i == len(nfs) - 1:
            lk = dict(STD)
        elif plus is not None and dr > 0:
            lk, ip = dict(plus[ip % len(plus)]), ip + 1
        elif minus is not None and dr < 0:
            lk, im = dict(minus[im % len(minus)]), im + 1
        else:
            lk = dict(looks[(i - 1) % len(looks)])
        if roll:
            lk['roll'] = roll * dr if i not in (0, len(nfs) - 1) else 0.0
        lk['dir'] = dr
        out.append((nf, lk))
    return out


HALF180 = [12] * 15                                        # 15 half bars at 240 bpm
BARS180 = [24] * 4 + [12] * 7                              # four bars, then seven half bars
BUILD180 = [24, 24] + [12] * 4 + [6] * 8 + [12] * 3          # bars, half bars, a burst of beats, half bars
LONG270 = [24] + [12] * 19 + [18]                          # a bar, nineteen half bars, three beats to finish
BUILD270 = [24] * 3 + [12] * 6 + [6] * 8 + [12] * 5 + [18]

GROUPS = [
    ('PP1', '240 bpm, Ping-Pong, Half Bar', 180, 'M240-9 again and again: a whip cut on beats 1 and 3 of every bar, every set-up whipping the other way round from the one before. On the excavator and the loader, then the lift down low and the excavator from up high.'),
    ('PP2', '240 bpm, Ping-Pong, Rhythms', 180, 'The bounce with other rhythms: bars then half bars, a build into a burst of cuts on every beat, pairs that whip the same way twice before they flip, and a pendulum where the picture tilts the way each whip goes.'),
    ('PP3', '240 bpm, Ping-Pong, Looks', 180, 'The bounce between opposite looks: high one way and low the other, close one way and wide the other, and two that rock back and forth round one side of the machine instead of travelling on round it.'),
    ('PP4', '240 bpm, Ping-Pong, 270', 270, 'The ping-pong at 270 frames: a bar, then half bars all the way, on each machine, and one that builds from bars to a burst of beats and back.'),
    ('PP5', '240 bpm, Ping-Pong, 270, Two', 270, 'More at 270 frames: rocking round one side, the pendulum, the see-saw between high and low, and pairs.'),
]


def _pp(sid, title, machine, n, batch, note, setups, rec, k=None):
    assert sum(nf for nf, _ in setups) == n, (sid, sum(nf for nf, _ in setups))
    d = dict(id=sid, title=title, machine=machine, n=n, bpm=240, batch=batch, base='M240-9', status='new', note=note, setups=setups, rec=rec)
    if k is not None:
        d['k'] = k
    return d


def _cuts_txt(nfs):
    a, out = 1, []
    for nf in nfs[:-1]:
        a += nf
        out.append(a)
    return out


PINGPONG = [
    _pp('M240-10', '240, Ping-Pong, Excavator', K, 180, 'PP1', 'M240-9 on the excavator: fifteen half-bar set-ups, each whipping the other way round from the last.',
        pingpong(HALF180, MIX), ['Cuts every 12 frames on beats 1 and 3 (f13 to f169); the whip flips direction at every cut']),
    _pp('M240-11', '240, Ping-Pong, Loader', S, 180, 'PP1', 'The same bounce round the loader, through a different run of views.',
        pingpong(HALF180, [HERO, HIGH34, DUTCH, LONG, FLOOR, OVER, CLOSE, DUTCH2, SIDE_HI, WIDE, TOP]), ['Cuts every 12 frames; the whip flips direction at every cut']),
    _pp('M240-12', '240, Ping-Pong, Low, Lift', J, 180, 'PP1', 'The ping-pong round the lift kept down low: floor level, low hero, close and Dutch views only.',
        pingpong(HALF180, LOW), ['Cuts every 12 frames; floor, low hero, close and Dutch set-ups only']),
    _pp('M240-13', '240, Ping-Pong, High, Excavator', K, 180, 'PP1', 'The ping-pong over the excavator from up high: over the top, top-down, high three-quarter and wide views.',
        pingpong(HALF180, HIGH), ['Cuts every 12 frames; set-ups 2.2-4.6 m up only']),
    _pp('M240-14', '240, Ping-Pong, Bars to Half Bars', S, 180, 'PP2', 'Four bars cut on the bar, then the bounce doubles to the half bar for the rest.',
        pingpong(BARS180, MIX), [f'Cuts on f25, f49, f73 (bars), then every 12 frames from f97; the whip flips at every cut']),
    _pp('M240-15', '240, Ping-Pong, Build and Burst', K, 180, 'PP2', 'Two bars cut on the bar, a bar on the half bar, then eight cuts on every beat (6 frames each), the direction flipping every time, and three half bars to land.',
        pingpong(BUILD180, MIX), ['Cuts on f25, f49 (bars), f61-f85 (half bars), every beat f97-f139, then f145, f157, f169']),
    _pp('M240-16', '240, Ping-Pong, Pairs', J, 180, 'PP2', 'Two set-ups whip the same way, then two the other way: a slower bounce, every bar.',
        pingpong(HALF180, MIX, pattern='pairs'), ['Cuts every 12 frames; the direction flips every second cut (every bar)']),
    _pp('M240-17', '240, Ping-Pong, Pendulum', S, 180, 'PP2', 'The bounce with the picture tilting 16 deg the way each set-up whips, so every cut swings it the other way like a pendulum.',
        pingpong(HALF180, FLAT, roll=16.0), ['Cuts every 12 frames; each set-up rolled 16 deg toward its whip, the roll flipping with the direction']),
    _pp('M240-18', '240, Ping-Pong, See-Saw', K, 180, 'PP3', 'High one way, low the other: every set-up that whips forward is high, every one that whips back is down at the floor.',
        pingpong(HALF180, MIX, plus=[OVER, HIGH34, TOP, DUTCH2], minus=[FLOOR, HERO, DUTCH]), ['Cuts every 12 frames; forward set-ups 2.2-4.6 m up, the ones back 0.2-0.6 m up']),
    _pp('M240-19', '240, Ping-Pong, Close and Wide', S, 180, 'PP3', 'Close one way, wide the other: forward set-ups close on 16-18 mm, the ones back far out on 30-38 mm.',
        pingpong(HALF180, MIX, plus=[CLOSE, HERO, dict(CLOSE, t=(-0.2, 0.0, 0.6))], minus=[LONG, WIDE, dict(LONG, h=0.6)]), ['Cuts every 12 frames; close 0.6-0.8x on 16-18 mm one way, 1.05-1.65x on 22-38 mm the other']),
    _pp('M240-20', '240, Ping-Pong, Rocking', J, 180, 'PP3', 'The bounce without travelling round: each cut lands only a few degrees on, so the camera rocks back and forth over one side of the lift and only lands on the other side at the end.',
        pingpong(HALF180, MIX), ['Cuts every 12 frames; each cut lands about 5 deg on from where the last set-up ended, so the view rocks over one side'], k=0),
    _pp('M240-21', '240, Ping-Pong, Rocking, Low', K, 180, 'PP3', 'Rocking over one side of the excavator, kept low and close.',
        pingpong(HALF180, LOW), ['Cuts every 12 frames, about 5 deg on each time; floor, low hero, close and Dutch set-ups'], k=0),
    _pp('M240-22', '240, Ping-Pong 270, Excavator', K, 270, 'PP4', 'A bar, then twenty half-bar set-ups bouncing round the excavator, three beats to finish.',
        pingpong(LONG270, MIX), ['Cuts on f25, then every 12 frames to f253 (beats 1 and 3); the whip flips at every cut']),
    _pp('M240-23', '240, Ping-Pong 270, Loader', S, 270, 'PP4', 'The long ping-pong round the loader.',
        pingpong(LONG270, [HERO, HIGH34, DUTCH, LONG, FLOOR, OVER, CLOSE, DUTCH2, SIDE_HI, WIDE, TOP]), ['Cuts on f25, then every 12 frames to f253']),
    _pp('M240-24', '240, Ping-Pong 270, Lift', J, 270, 'PP4', 'The long ping-pong round the lift, mixing low and high views.',
        pingpong(LONG270, [FLOOR, OVER, HERO, HIGH34, DUTCH, TOP, CLOSE, WIDE]), ['Cuts on f25, then every 12 frames to f253; low and high views in turn']),
    _pp('M240-25', '240, Ping-Pong 270, Build', K, 270, 'PP4', 'Three bars on the bar, six half bars, a burst of eight beats, five half bars and three beats to land.',
        pingpong(BUILD270, MIX), ['Cuts on f25, f49, f73, every 12 frames f85-f145, every beat f145-f187, every 12 frames f193-f241, f253']),
    _pp('M240-26', '240, Ping-Pong 270, Rocking', S, 270, 'PP5', 'Rocking back and forth over one side of the loader for 270 frames before it lands on the other side.',
        pingpong(LONG270, MIX), ['Cuts every 12 frames, a few degrees on each time'], k=0),
    _pp('M240-27', '240, Ping-Pong 270, Pendulum', J, 270, 'PP5', 'The pendulum at 270 frames round the lift: each whip tilts the picture its way.',
        pingpong(LONG270, FLAT, roll=16.0), ['Cuts every 12 frames; each set-up rolled 16 deg toward its whip']),
    _pp('M240-28', '240, Ping-Pong 270, See-Saw', K, 270, 'PP5', 'High one way, low the other, for 270 frames round the excavator.',
        pingpong(LONG270, MIX, plus=[OVER, HIGH34, TOP, DUTCH2, WIDE], minus=[FLOOR, HERO, DUTCH]), ['Cuts every 12 frames; forward set-ups high, the ones back at the floor']),
    _pp('M240-29', '240, Ping-Pong 270, Pairs', S, 270, 'PP5', 'Pairs at 270 frames: two set-ups one way, two the other.',
        pingpong(LONG270, MIX, pattern='pairs'), ['Cuts every 12 frames; the direction flips every second cut']),
]

# ------------------------------------------------------------------------- C15-8 and C15-9 as seamless loops
def _loop_wmid(n, snaps, turns):
    """Steady middle speed for a seamless loop: the whole shot sweeps 360 x turns - 14.2 deg, so frame n + 1 is frame 1
    again, still at whip speed (the C-shot loop), with the snaps added."""
    return CC.wmid_for(n, 360.0 * turns - CC.WE - sum(s[1] for s in snaps))


C15_10_SNAPS = [(1 + 12 * b, 36.0) for b in range(1, 16)]             # every beat but the downbeat of bar 1 (the loop whip)
C15_11_SNAPS = [(1 + 24 * b, 80.0, 1.8) for b in range(1, 8)]          # beats 1 and 3 of every bar but the loop point

C_GROUPS = [
    ('C15L', 'Low and Close, on the Beat, Loops', 'C15-8', 'C15-8 and C15-9 as seamless loops: four bars at 120 bpm, the whip at the loop point landing on the downbeat, so they play round and round on the beat.'),
]

LOOPS = [
    dict(id='C15-10', title='Whip, Low and Close, Loader, Beat Snaps, Loop', machine=S, n=192, batch='C15L', base='C15-8', bpm=120,
         note='C15-8 as a seamless loop: four bars, a 36 deg snap on every beat and the whip at the loop point on the downbeat, the tilt rocking once a bar.',
         edge=6, wmid=_loop_wmid(192, C15_10_SNAPS, 3), snaps=C15_10_SNAPS, h=[(0.12, 0.3), (0.88, 0.3)], d=[(0.12, 0.62), (0.88, 0.62)],
         lens=[(0.12, 18.0), (0.88, 18.0)], wave=dict(period=48.0, tz=0.6, h=0.14), loop_turns=3,
         rec=['192 frames = four bars at 120 bpm; the last frame steps into frame 1 at whip speed, on the downbeat',
              'Snaps of 36 deg in about 5 frames on every other beat, f13 to f181; a steady {w:.1f} deg/frame between them; three turns in all',
              'The aim rocks 0.6 m once a bar: up on beat 2, down on beat 4']),
    dict(id='C15-11', title='Whip, Low and Close, Loader, Half-Bar Whips, Loop', machine=S, n=192, batch='C15L', base='C15-9', bpm=120,
         note='C15-9 as a seamless loop: four bars with an 80 deg whip on beats 1 and 3 and the loop whip on the downbeat, each one diagonal with the tilt.',
         edge=6, wmid=_loop_wmid(192, C15_11_SNAPS, 3), snaps=C15_11_SNAPS, h=[(0.12, 0.3), (0.88, 0.3)], d=[(0.12, 0.62), (0.88, 0.62)],
         lens=[(0.12, 18.0), (0.88, 18.0)], wave=dict(period=48.0, tz=0.6, h=0.14), loop_turns=3,
         rec=['192 frames = four bars at 120 bpm; seamless: the last frame steps into frame 1 at whip speed',
              'Whips of 80 deg in about 7 frames on f25, f49 ... f169 (beats 1 and 3); a steady {w:.1f} deg/frame between them; three turns in all',
              'The aim rocks 0.6 m once a bar, level (and moving fastest) on every whip']),
]
for _s in LOOPS:
    _s['rec'] = [r.format(w=_s['wmid']) for r in _s['rec']]

# ------------------------------------------------------------------------- lights on the beat
LGROUPS = [
    ('L120', '120 bpm, Lights', 120, 'Lights on the beat at 120: the floor ring flashing on every beat, a lamp chase stepping a lamp a beat as the camera snaps round, lights above flickering on like fluorescent tubes on every beat, and the floor lamps flickering on one per beat until a warehouse light clunks on with the cut.'),
    ('L240', '240 bpm, Lights', 240, 'The same four ideas at 240: a beat is only 6 frames, so the flashes strobe, the chase races, the lights above flicker under ping-pong cuts, and the lamps come on every other beat.'),
    ('L60', '60 bpm, Lights', 60, 'The four at 60: a beat is a full second, so every flash and flicker has room to fade, the chase whips 90 deg a beat, and the lamps come on two at a time.'),
]
LIGHT_KEEP = dict(Top=0.25, Rim_L=0.3, Rim_R=0.3)     # the review stage left on dimly, so the machine reads between flashes


def _l(sid, title, machine, bpm, batch, note, cam, lights, rec):
    d = dict(id=sid, title=title, machine=machine, n=192, bpm=bpm, batch=batch, status='new', note=note, lights=lights, rec=rec)
    d.update(cam)
    return d


def _beats(bl, *bs):
    return [1 + bl * b for b in bs]


LIGHTS = [
    # 120 bpm: beat 12 f, bar 48 f
    _l('M120-12', '120, Beat Flash', K, 120, 'L120', 'A ring of floor lamps round the excavator flashes on every beat, brightest on the downbeat, and the camera cuts on every bar.',
       dict(setups=[(48, dict(STD, wmid=1.0)), (48, dict(SIDE_HI, wmid=1.0)), (48, dict(HIGH34, wmid=1.0)), (48, dict(STD, wmid=1.0))]),
       dict(kind='flash'), ['Twelve floor lamps flash to full on each downbeat and to 60 % on beats 2-4, fading over about 4 frames; a faint glow between', 'Cuts on f49, f97, f145']),
    _l('M120-13', '120, Lamp Chase on the Beat', S, 120, 'L120', 'The camera snaps 40 deg round the loader on every beat and the floor lamp it lands by flickers on, so a chase of lamps follows it round, fading behind.',
       dict(kind='snaporbit', period=12, laps=2, snap=40.0, snap_w=1.0, h=1.0, lens=24.0),
       dict(kind='chase'), ['Snap orbit as M120-11: 40 deg on every beat, two laps; loops', 'On each beat the lamp nearest the camera flickers on and fades over a beat and a half']),
    _l('M120-14', '120, Flicker From Above', J, 120, 'L120', 'Lights above the lift flicker on like fluorescent tubes on every beat, a few at a time and all together on the downbeat, with a cut on every beat.',
       dict(setups=[(12, STD), (12, HIGH34), (12, FLOOR), (12, LONG), (12, CLOSE), (12, OVER), (12, DUTCH), (12, HERO),
                    (12, SIDE_HI), (12, DUTCH2), (12, FLOOR), (12, TOP), (12, CLOSE), (12, WIDE), (12, LONG), (12, STD)]),
       dict(kind='flicker'), ['Sixteen white lights above, aimed in: on each beat a third of them flicker on (on, off, on, off, on in 5 frames) and fade over the beat; all of them on the downbeat', 'A whip cut on every beat as M120-8']),
    _l('M120-15', '120, Lights On, on the Beat', K, 120, 'L120', 'The floor lamps flicker on one per beat round the excavator, and on the downbeat of bar 4 the camera cuts as a warehouse light clunks on above.',
       dict(setups=[(144, dict(STD, wmid=1.4)), (48, dict(HIGH34, wmid=1.0, to=STD))]),
       dict(kind='lightson', per_beat=1, ware=[145]), ['Twelve lamps on beats 1-12 (f1-f133), each with a flicker, all staying on', 'A warehouse light clunks on at f145 with the cut (bar 4)']),
    # 240 bpm: beat 6 f, bar 24 f
    _l('M240-30', '240, Beat Flash', S, 240, 'L240', 'The floor ring round the loader flashes on every beat, a strobe at 240, brightest on each downbeat, with a cut on every bar.',
       dict(setups=[(24, STD), (24, DUTCH), (24, HIGH34), (24, FLOOR), (24, OVER), (24, CLOSE), (24, LONG), (24, STD)]),
       dict(kind='flash'), ['Twelve floor lamps flash on every beat (every 6 frames), full on the downbeats, fading over 2 frames', 'Cuts every 24 frames (every bar)']),
    _l('M240-31', '240, Lamp Chase on the Beat', J, 240, 'L240', 'The camera snaps round the lift on every beat and a lamp flickers on where it lands: a racing chase, three laps in eight bars.',
       dict(kind='snaporbit', period=6, laps=3, snap=30.0, snap_w=0.8, h=1.1, lens=24.0),
       dict(kind='chase'), ['30 deg snaps on every beat (every 6 frames), three laps; loops', 'Each beat the lamp by the camera flickers on and fades over a beat and a half']),
    _l('M240-32', '240, Flicker From Above, Ping-Pong', K, 240, 'L240', 'Lights above the excavator flicker on with every beat over M240-9\'s ping-pong cuts, all of them on the downbeat.',
       dict(setups=pingpong([24] + [12] * 14, MIX)),
       dict(kind='flicker'), ['Fourteen white lights above flicker on every beat, a third at a time, all on the downbeat', 'Ping-pong cuts every 12 frames as M240-9']),
    _l('M240-33', '240, Lights On, on the Beat', S, 240, 'L240', 'The floor lamps flicker on every other beat round the loader, then warehouse lights clunk on with the cuts on the downbeats of bars 7 and 8.',
       dict(setups=[(144, dict(STD, wmid=0.35)), (24, dict(HIGH34, wmid=1.0)), (24, dict(WIDE, wmid=1.0, to=STD))]),
       dict(kind='lightson', per_beat=0.5, ware=[145, 169]), ['Twelve lamps on every other beat (f1-f133)', 'Warehouse lights clunk on at f145 and f169 with the cuts']),
    # 60 bpm: beat 24 f, bar 96 f
    _l('M60-11', '60, Beat Flash', J, 60, 'L60', 'The floor lamps round the lift flash on every beat and fade slowly across it, brightest on the downbeat, with a whip cut on beats 1 and 3.',
       dict(setups=[(48, dict(STD, wmid=1.0)), (48, dict(FLOOR, wmid=1.0)), (48, dict(HIGH34, wmid=1.0)), (48, dict(STD, wmid=1.0))]),
       dict(kind='flash'), ['Fourteen floor lamps flash on every beat (every 24 frames), fading over about 8 frames', 'Cuts on f49, f97, f145 (beats 1 and 3)']),
    _l('M60-12', '60, Lamp Chase on the Beat', K, 60, 'L60', 'A 70 deg whip round the excavator on every beat, and the lamp it lands by flickers on and glows for the whole beat before it fades.',
       dict(kind='snaporbit', period=24, laps=2, snap=70.0, snap_w=1.3, h=1.0, lens=24.0),
       dict(kind='chase'), ['70 deg whips on every beat (every 24 frames), two laps; loops', 'Each beat the lamp by the camera flickers on and fades over a beat and a half']),
    _l('M60-13', '60, Flicker From Above', S, 60, 'L60', 'Lights above the loader flicker on with every beat and cut, and hang on a little before they fade.',
       dict(setups=[(24, STD), (24, HERO), (24, HIGH34), (24, DUTCH), (24, CLOSE), (24, OVER), (24, LONG), (24, STD)]),
       dict(kind='flicker'), ['Twelve white lights above flicker on every beat, a third at a time, all on the downbeats', 'A whip cut on every beat as M60-3']),
    _l('M60-14', '60, Lights On, on the Beat', J, 60, 'L60', 'The floor lamps flicker on two at a time on each beat round the lift, then a warehouse light clunks on with the cut on beat 3 of bar 2.',
       dict(setups=[(144, dict(STD, wmid=1.4)), (48, dict(HIGH34, wmid=1.0, to=STD))]),
       dict(kind='lightson', per_beat=2, ware=[145], count=12), ['Twelve lamps, two per beat on beats 1-6 (f1-f121)', 'A warehouse light clunks on at f145 with the cut (beat 3 of bar 2)']),
]

BEATS = PINGPONG + LIGHTS
SPECS = LOOPS

assert len({s['id'] for s in BEATS + SPECS}) == len(BEATS) + len(SPECS)
for _b in BEATS:
    if _b.get('kind') not in ('orbit', 'snaporbit'):
        assert sum(nf for nf, _ in _b['setups']) == _b['n'], _b['id']
