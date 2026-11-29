"""
cuts_spec_r14.py - round 14 music shots, as data (beatcore.py): your round-13 notes asked for the cuts to hit the beat
with no screen pumps (the zooms and pushes on the beat go in the edit later), so every M shot here is camera moves and
cuts only: no lens punches, no dolly pushes. Iterations of the M shots you left that note on, then new ones at 120, 240
and 60 bpm, and C15-7 locked to a 120 bpm beat.
"""
from . import cutcore as CC
from .cuts_spec_r13 import STD, SIDE_HI, TOP, FLOOR, HIGH34, LONG, DUTCH, DUTCH2, CLOSE, WIDE

K, J, S = 'KX033', 'JLG450AJ', 'SCL1000'

# two more looks for the new shots
HERO = dict(h=0.4, d=0.78, lens=16.0, t=(0.0, 0.0, 0.95))          # low, wide lens, looking up at the machine
OVER = dict(h=3.8, d=0.7, lens=20.0, t=(0.0, 0.0, 0.35))           # high over the top, looking down at it

PUMP_NOTE = 'No screen pumps: you said the zooms on the beat will go in the edit, so the camera only cuts and moves.'


def _snap_beats(nf, bl, skip=(0,)):
    """Beat numbers inside a set-up of nf frames (0 = its first frame), leaving out `skip`."""
    return [b for b in range(int(round(nf / bl))) if b not in skip]


MGROUPS = [
    ('M120', '120 bpm', 'A beat is 12 frames and a bar 48, so the 192 frames are four bars. The first three are your notes on M120-1, -2 and -4 with the punches and pushes taken out; the rest are new: a cut on every beat, a build-up, a cut on every bar with a snap on the other beats, and an orbit that snaps on every beat and never cuts.'),
    ('M240', '240 bpm', 'A beat is 6 frames and a bar 24, so the 192 frames are eight bars. M240-1 and -2 without their pushes and punches, then three new ones in the spirit of M240-3: the half-bar cuts on the loader, a build that ends in a bar of cuts on every beat, and ping-pong cuts that whip the other way round at every cut.'),
    ('M60', '60 bpm', 'A beat is 24 frames and a bar 96, so the 192 frames are two bars. M60-1 and M60-4 without their lens moves, M60-2 again (it never had any), then four new ones: a cut on every beat on the excavator, a bar cut with a whip round the orbit on the other beats, half-bar cuts with a snap between, and a build-up.'),
]

BEATS = [
    # --------------------------------------------------------------------- 120 bpm: beat 12 f, bar 48 f
    dict(id='M120-5', title='120, Bar Cuts', machine=S, n=192, bpm=120, batch='M120', base='M120-1',
         note='M120-1 with the lens punches taken out: a whip cut on every downbeat, four set-ups of a bar each, and nothing else moving on the beat.',
         setups=[(48, dict(STD, wmid=1.2)), (48, dict(SIDE_HI, wmid=1.2)), (48, dict(TOP, wmid=1.2)), (48, dict(STD, wmid=1.2))],
         rec=['Cuts on f49, f97 and f145 (bars 2, 3 and 4); set-ups: standard, side 1.8 m, top 4.6 m, standard', 'A steady 1.2 deg/frame between the whips; no punches']),
    dict(id='M120-6', title='120, Half-Bar Cuts', machine=K, n=192, bpm=120, batch='M120', base='M120-2',
         note='M120-2 with the punches on 2 and 4 taken out: a whip cut on beats 1 and 3 of every bar, eight set-ups of two beats.',
         setups=[(24, STD), (24, FLOOR), (24, HIGH34), (24, LONG), (24, DUTCH), (24, TOP), (24, CLOSE), (24, STD)],
         rec=['Cuts every 24 frames (beats 1 and 3): standard, floor, high three-quarter, 38 mm, Dutch, top, close, standard']),
    dict(id='M120-7', title='120, Bar Cuts, Close and Wide', machine=K, n=192, bpm=120, batch='M120', base='M120-4',
         note='M120-4 with the pushes on 2 and 4 taken out: a whip cut on every downbeat between a standard, a close and a high wide set-up.',
         setups=[(48, dict(STD, wmid=1.0)), (48, dict(CLOSE, wmid=1.0)), (48, dict(WIDE, wmid=1.0)), (48, dict(STD, wmid=1.0))],
         rec=['Cuts on f49, f97, f145; standard, close, wide 3 m up, standard', 'A steady 1 deg/frame between the whips; no pushes']),
    dict(id='M120-8', title='120, Beat Cuts', machine=K, n=192, bpm=120, batch='M120', kind='new',
         note='A whip cut on every beat: sixteen set-ups of 12 frames, the same cutting as M240-3 (which you loved), here on the excavator and on the beat at 120.',
         setups=[(12, STD), (12, FLOOR), (12, OVER), (12, CLOSE), (12, LONG), (12, DUTCH), (12, HIGH34), (12, HERO),
                 (12, SIDE_HI), (12, DUTCH2), (12, FLOOR), (12, TOP), (12, CLOSE), (12, WIDE), (12, LONG), (12, STD)],
         rec=['Cuts every 12 frames, on every beat (f13, f25 ... f181): sixteen set-ups through floor, over the top, close, 38 mm, Dutch, low hero and high views']),
    dict(id='M120-9', title='120, Build-Up', machine=S, n=192, bpm=120, batch='M120', kind='new',
         note='The cutting speeds up bar by bar: one set-up for bar 1, two for bar 2, four for bar 3 (a cut on every beat), then one long set-up for bar 4 to land on.',
         setups=[(48, dict(STD, wmid=1.0)), (24, FLOOR), (24, HIGH34), (12, CLOSE), (12, DUTCH), (12, OVER), (12, HERO), (48, dict(WIDE, wmid=1.0, to=STD))],
         rec=['Bar 1 one set-up, bar 2 cut on beat 3 (f73), bar 3 cut on every beat (f97, f109, f121, f133), bar 4 one set-up from f145',
              'The last set-up opens high and wide and settles to the standard framing for the whip out']),
    dict(id='M120-10', title='120, Bar Cuts, Beat Snaps', machine=J, n=192, bpm=120, batch='M120', kind='new',
         note='A hit on every beat without a pump: a whip cut on each downbeat and a 40 deg snap round the orbit on beats 2, 3 and 4.',
         setups=[(48, dict(STD, wmid=0.4, snap=40.0, snap_beats=[1, 2, 3])), (48, dict(HIGH34, wmid=0.4, snap=40.0, snap_beats=[1, 2, 3])),
                 (48, dict(FLOOR, wmid=0.4, snap=40.0, snap_beats=[1, 2, 3])), (48, dict(STD, wmid=0.4, snap=40.0, snap_beats=[1, 2, 3]))],
         rec=['Cuts on f49, f97, f145; snaps of 40 deg in about 5 frames on beats 2, 3 and 4 of every bar (f13, f25, f37, f61 ...)', 'A 0.4 deg/frame drift between the snaps, so it never stops']),
    dict(id='M120-11', title='120, Snap Orbit', machine=S, n=192, bpm=120, batch='M120', kind='snaporbit',
         note='No cuts: one orbit that snaps 40 deg round on every beat and barely drifts between, two laps in four bars; loops.',
         period=12, laps=2, snap=40.0, snap_w=1.0, h=1.0, lens=24.0,
         rec=['A 40 deg snap centred on every beat (f1, f13 ... f181): about 10 deg/frame through the snap, 0.4 deg/frame between', 'Two laps in 192 frames; frame 1 follows the last frame on the beat']),
    # --------------------------------------------------------------------- 240 bpm: beat 6 f, bar 24 f
    dict(id='M240-5', title='240, Bar Cuts', machine=K, n=192, bpm=240, batch='M240', base='M240-1',
         note='M240-1 with the pushes on beat 3 taken out: a whip cut on every downbeat, eight set-ups of one bar.',
         setups=[(24, STD), (24, DUTCH), (24, TOP), (24, FLOOR), (24, HIGH34), (24, CLOSE), (24, LONG), (24, STD)],
         rec=['Cuts every 24 frames (every bar): standard, Dutch, top, floor, high three-quarter, close, 38 mm, standard']),
    dict(id='M240-6', title='240, Two-Bar Cuts', machine=S, n=192, bpm=240, batch='M240', base='M240-2',
         note='M240-2 with the lens punches taken out: a whip cut every two bars.',
         setups=[(48, dict(STD, wmid=1.2)), (48, dict(FLOOR, wmid=1.2)), (48, dict(HIGH34, wmid=1.2)), (48, dict(STD, wmid=1.2))],
         rec=['Cuts on f49, f97, f145 (every two bars); a steady 1.2 deg/frame between the whips']),
    dict(id='M240-7', title='240, Half-Bar Cuts, Loader', machine=S, n=192, bpm=240, batch='M240', status='new', base='M240-3',
         note='M240-3\'s high energy on the loader: a whip cut on beats 1 and 3 of every bar, sixteen set-ups of 12 frames, all whip.',
         setups=[(12, STD), (12, HERO), (12, HIGH34), (12, DUTCH), (12, FLOOR), (12, OVER), (12, CLOSE), (12, LONG),
                 (12, DUTCH2), (12, FLOOR), (12, SIDE_HI), (12, HERO), (12, TOP), (12, CLOSE), (12, WIDE), (12, STD)],
         rec=['Cuts every 12 frames (beats 1 and 3): sixteen set-ups through low hero, high, Dutch, floor, over the top, close and 38 mm views']),
    dict(id='M240-8', title='240, Build and Drop', machine=K, n=192, bpm=240, batch='M240', kind='new',
         note='Two bars cut on the bar, two on the half bar, then two bars with a cut on every beat (6 frames, pure whip) before it drops into two bars of one long set-up.',
         setups=[(24, STD), (24, DUTCH), (12, FLOOR), (12, HIGH34), (12, CLOSE), (12, TOP),
                 (6, LONG), (6, DUTCH2), (6, FLOOR), (6, SIDE_HI), (6, CLOSE), (6, HIGH34), (6, HERO), (6, OVER),
                 (48, dict(WIDE, wmid=1.0, to=STD))],
         rec=['Cuts on f25 and f49 (the bar), f61, f73, f85 (the half bar), then every beat from f97 to f139, then one set-up from f145 (the drop)',
              'The last set-up opens high and wide and settles to the standard framing for the whip out']),
    dict(id='M240-9', title='240, Ping-Pong Cuts', machine=J, n=192, bpm=240, batch='M240', kind='new',
         note='A whip cut on beats 1 and 3, and every set-up whips the other way round from the one before, so each cut bounces back: left, right, left, on the half bar.',
         setups=[(24, STD)] + [(12, dict(lk, dir=(-1 if i % 2 == 0 else 1))) for i, lk in enumerate(
             [HIGH34, FLOOR, DUTCH, CLOSE, OVER, LONG, HERO, DUTCH2, SIDE_HI, FLOOR, TOP, CLOSE, HIGH34, STD])],
         rec=['A first set-up of a bar, then cuts every 12 frames (beats 1 and 3) from f25; the whip direction flips at every cut, and the last set-up whips out the standard way']),
    # --------------------------------------------------------------------- 60 bpm: beat 24 f, bar 96 f
    dict(id='M60-5', title='60, Bar Cut', machine=K, n=192, bpm=60, batch='M60', base='M60-1',
         note='M60-1 with the breathing lens taken out: one whip cut on the downbeat of bar 2; the second set-up opens high and settles to the standard view by the whip out.',
         setups=[(96, dict(STD, wmid=1.35)), (96, dict(HIGH34, wmid=1.35, to=STD))],
         rec=['Cut on f97 (bar 2); 1.35 deg/frame between the whips', 'The second set-up starts 2.8 m up and eases down to the standard framing by the last frame']),
    dict(id='M60-6', title='60, Whip on the Beat', machine=S, n=192, bpm=60, batch='M60', kind='orbit', base='M60-4',
         note='M60-4 with the lens punches on the downbeats taken out: one continuous orbit that whips past on every beat and slows between; loops.',
         period=24, laps=2, a=0.72, punch=[], h=1.0, lens=24.0,
         rec=['Two laps; the orbit peaks at 1.7x its average speed exactly on every beat (every 24 frames) and slows to 0.3x between; loops']),
    dict(id='M60-7', title='60, Beat Cuts, Excavator', machine=K, n=192, bpm=60, batch='M60', status='new', base='M60-3',
         note='Your M60-3 on the excavator: a whip cut on every beat, eight set-ups of one beat each.',
         setups=[(24, STD), (24, HERO), (24, HIGH34), (24, DUTCH), (24, CLOSE), (24, OVER), (24, LONG), (24, STD)],
         rec=['Cuts every 24 frames: standard, low hero, high three-quarter, Dutch, close, over the top, 38 mm, standard']),
    dict(id='M60-8', title='60, Bar Cut, Beat Snaps', machine=S, n=192, bpm=60, batch='M60', kind='new',
         note='A hit on every beat: a whip cut on each downbeat and a 70 deg whip round the orbit on beats 2, 3 and 4, nearly as fast as the cut whips.',
         setups=[(96, dict(STD, wmid=1.0, snap=70.0, snap_beats=[1, 2, 3])), (96, dict(HIGH34, wmid=1.0, snap=70.0, snap_beats=[1, 2, 3], to=STD))],
         rec=['Cut on f97 (bar 2); 70 deg whips in about 5 frames on f25, f49, f73, f121, f145, f169', 'A 1 deg/frame drift between them; the second bar opens high and settles to the standard framing']),
    dict(id='M60-9', title='60, Half-Bar Cuts, Snap Between', machine=J, n=192, bpm=60, batch='M60', kind='new',
         note='A whip cut on beats 1 and 3 and a snap round the orbit on beats 2 and 4, so every beat lands: cut, snap, cut, snap.',
         setups=[(48, dict(STD, wmid=0.6, snap=50.0, snap_beats=[1])), (48, dict(FLOOR, wmid=0.6, snap=50.0, snap_beats=[1])),
                 (48, dict(DUTCH2, wmid=0.6, snap=50.0, snap_beats=[1])), (48, dict(STD, wmid=0.6, snap=50.0, snap_beats=[1]))],
         rec=['Cuts on f49, f97, f145 (beats 1 and 3); 50 deg snaps on f25, f73, f121, f169 (beats 2 and 4)', 'Standard, floor, high Dutch, standard; a 0.6 deg/frame drift']),
    dict(id='M60-10', title='60, Build-Up', machine=J, n=192, bpm=60, batch='M60', kind='new',
         note='The cutting speeds up to the end: one set-up for the first bar, then a half bar, then a cut on each of the last two beats.',
         setups=[(96, dict(STD, wmid=1.2)), (48, dict(HIGH34, wmid=1.0)), (24, FLOOR), (24, dict(CLOSE, to=STD))],
         rec=['Cuts on f97 (bar 2), f145 (beat 3) and f169 (beat 4)', 'Standard, high three-quarter, floor, then close settling to the standard framing for the whip out']),
]

# M60-2 never had a pump: it is shown again unchanged from round 13 (no new render)
RELIST = {'M60-2': 'M60-2 never had a punch or a push: its cuts already land on beats 1 and 3 (f49, f97, f145) and nothing else moves on the beat. It is here again, unchanged, so you can keep it, or tell me what read as a pump.'}

# ------------------------------------------------------------------------- C15-7 snapped to a 120 bpm beat
C_GROUPS = [
    ('C15b', 'Low and Close, on the Beat', 'C15-7', 'Your C15-7, the loader low and close with the tilt carried through the whips, locked to a 4/4 beat at 120 bpm: 96 frames (two bars) instead of 90, starting on a downbeat, with snaps round the orbit landing on the beat and the up and down tilt timed to the bar. Both still start and end on O2b-4\'s whip, at -90 and +90 deg, so they cut into every C shot.'),
]


def _c15_wmid(n, snaps, turns=1):
    """Steady middle speed so the shot still ends on +90 deg (+ whole turns) with the snaps added."""
    return CC.wmid_for(n, CC.TH1 - CC.TH0 + 360.0 * turns - sum(s[1] for s in snaps))


C15_8_SNAPS = [(1 + 12 * b, 36.0) for b in range(1, 8)]               # beats 2 to 8: f13 ... f85
C15_9_SNAPS = [(1 + 24 * b, 80.0, 1.8) for b in range(1, 4)]          # beats 3, 5, 7: f25, f49, f73

SPECS = [
    dict(id='C15-8', title='Whip, Low and Close, Loader, Beat Snaps', machine=S, n=96, batch='C15b', base='C15-7', bpm=120,
         note='C15-7 on a 120 bpm beat: a 36 deg snap round the orbit on every beat between the whips, and the tilt rocking once a bar, up on beat 2 and down on beat 4.',
         edge=6, wmid=_c15_wmid(96, C15_8_SNAPS), snaps=C15_8_SNAPS, h=[(0.12, 0.3), (0.88, 0.3)], d=[(0.12, 0.62), (0.88, 0.62)],
         lens=[(0.12, 18.0), (0.88, 18.0)], wave=dict(period=48.0, tz=0.6, h=0.14),
         rec=['96 frames = two bars at 120 bpm; whip in on the downbeat (f1), whip out into the next downbeat (f97)',
              'Snaps of 36 deg in about 5 frames on every beat, f13 to f85; a steady {w:.1f} deg/frame between them',
              'The aim rocks 0.6 m once a bar: highest on beat 2 (f13, f61), lowest on beat 4 (f37, f85), level on 1 and 3']),
    dict(id='C15-9', title='Whip, Low and Close, Loader, Half-Bar Whips', machine=S, n=96, batch='C15b', base='C15-7', bpm=120,
         note='C15-7 on a 120 bpm beat with fewer, bigger moves: an 80 deg whip round the orbit on beats 1 and 3 between the end whips, each one diagonal because the tilt is rising or falling fastest right on it.',
         edge=6, wmid=_c15_wmid(96, C15_9_SNAPS), snaps=C15_9_SNAPS, h=[(0.12, 0.3), (0.88, 0.3)], d=[(0.12, 0.62), (0.88, 0.62)],
         lens=[(0.12, 18.0), (0.88, 18.0)], wave=dict(period=48.0, tz=0.6, h=0.14),
         rec=['96 frames = two bars at 120 bpm; whip in on the downbeat, whip out into the next one',
              'Whips of 80 deg in about 7 frames on f25, f49 and f73 (beats 1 and 3); a steady {w:.1f} deg/frame between them',
              'The aim rocks 0.6 m once a bar, passing level (and moving fastest) on every whip']),
]
for _s in SPECS:
    _s['rec'] = [r.format(w=_s['wmid']) for r in _s['rec']]

assert len({s['id'] for s in SPECS + BEATS}) == len(SPECS) + len(BEATS)
for _b in BEATS:
    if _b.get('kind') not in ('orbit', 'snaporbit'):
        assert sum(nf for nf, _ in _b['setups']) == _b['n'], _b['id']
