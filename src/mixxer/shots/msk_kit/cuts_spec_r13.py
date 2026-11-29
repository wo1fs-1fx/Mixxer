"""
cuts_spec_r13.py - round 13 cut shots, as data: the C iterations from your round-12 notes, and the M batches (music):
cuts and accents locked to a 4/4 beat at 60, 120 and 240 bpm (beatcore.py). Same O2b-4 whip at both ends of every shot,
so they all still cut into each other and into any C shot.
"""
K, J, S = 'KX033', 'JLG450AJ', 'SCL1000'

# batch key -> (title, base shot, what changed)
GROUPS = [
    ('C13i', 'Barrel Roll, 270', 'C13', 'Two readings of "only a 270": the orbit covers 270 deg instead of nearly a full turn with the full roll (-4), or the picture rolls 270 deg and whips out on its side (-5).'),
    ('C15i', 'Low and Close, Bobbing Through', 'C15', 'The up and down tilt now runs from the first frame to the last, so it carries on through the whips at both ends instead of levelling off before them.'),
    ('C17i', 'Snaps, Smooth Run Out', 'C17', 'Around f60 the camera stopped dead after the second snap and then crept into the whip. Now the holds drift at a steady pace with no stop: -3 adds a third snap at f62, -4 keeps two snaps and drifts smoothly into the whip.'),
    ('C36i', 'Barrel Roll Lap, Seamless', 'C36', 'Seamless loops: the last frame steps straight into frame 1 at whip speed, two turns (-3) or one slower turn (-4), the roll stretched over the middle.'),
]

SPECS = [
    # C13-2: "can we make this only do like a 270 instead of the ..."
    dict(id='C13-4', title='Whip, Roll, 270 Orbit', machine=K, n=90, batch='C13i', base='C13-2',
         note='C13-2 orbiting 270 deg in all instead of 330: a slower lap through the full barrel roll.',
         edge=6, wmid=1.83, roll=[(0.12, 0.0), (0.62, 360.0)], roll_end=360.0,
         rec=['Steady 1.8 deg/frame orbit (270 deg in all with the whips); the picture rolls 360 deg from f15 to f53']),
    dict(id='C13-5', title='Whip, Roll 270, Out Sideways', machine=K, n=90, batch='C13i', base='C13-2',
         note='C13-2 rolling 270 deg instead of a full turn: it whips out with the picture on its side, so the whip out streaks up the frame.',
         edge=6, wmid=2.6, roll=[(0.12, 0.0), (0.62, 270.0)], roll_end=270.0,
         rec=['Steady 2.6 deg/frame orbit; the picture rolls 270 deg from f15 to f53 and stays on its side into the whip out']),
    # C15-2: "keep that up and down momentum carrying through the inverse s curve"
    dict(id='C15-6', title='Whip, Low and Close, Bobbing Through', machine=K, n=90, batch='C15i', base='C15-2',
         note='C15-2 with the up and down tilt carried through the whips: it whips in already tilting up, rocks up the arm and down to the tracks, and whips out tilting down.',
         edge=6, wmid=1.8, h=[(0.12, 0.5), (0.88, 0.5)], d=[(0.12, 0.62), (0.88, 0.62)], lens=[(0.12, 20.0), (0.88, 20.0)],
         wave=dict(cycles=1.5, tz=1.1, h=0.22, lag=0.06),
         rec=['Steady 1.8 deg/frame orbit at 0.5 m, 0.62x, 20 mm', 'Aim rocks up and down 1.1 m on 1.5 slow waves from frame 1 to frame 90 (the camera bobs 0.22 m with it), passing the standard framing on the first and last frames while still moving']),
    dict(id='C15-7', title='Whip, Low and Close, Loader, Bobbing', machine=S, n=90, batch='C15i', base='C15-5',
         note='Your kept C15-5 on the loader with the same tilt carried through both whips.',
         edge=6, wmid=2.0, h=[(0.12, 0.3), (0.88, 0.3)], d=[(0.12, 0.62), (0.88, 0.62)], lens=[(0.12, 18.0), (0.88, 18.0)],
         wave=dict(cycles=1.5, tz=0.6, h=0.14, lag=0.06),
         rec=['Steady 2 deg/frame orbit at 0.3 m, 0.62x, 18 mm', 'Aim rocks up and down 0.6 m on 1.5 waves through the whole shot']),
    # C17-2: "the final stretch 60~ - 80 seem a bit off"
    dict(id='C17-3', title='Whip, Three Snaps', machine=J, n=90, batch='C17i', base='C17-2',
         note='C17-2 with a third snap at f62 and the holds drifting at a steady 0.8 deg/frame, so it never stops before the whip.',
         wmid=0.8, snaps=[(18, 40.0), (40, 40.0), (62, 40.0)],
         rec=['Snaps of 40 deg in about 5 frames on f18, f40 and f62; a steady 0.8 deg/frame drift between them and into the whip']),
    dict(id='C17-4', title='Whip, Two Snaps, Smooth Run Out', machine=J, n=90, batch='C17i', base='C17-2',
         note='C17-2 with the two snaps and the stop after them taken out: the last hold drifts on at a steady pace and runs straight into the whip.',
         wmid=1.0, snaps=[(19, 40.0), (43, 40.0)],
         rec=['Snaps of 40 deg on f19 and f43; a steady 1 deg/frame drift between them and all the way into the whip']),
    # C36-2: "can u have this one loop a bit smooth"
    dict(id='C36-3', title='Whip, Barrel Roll Lap, Seamless', machine=K, n=180, batch='C36i', base='C36-2',
         note='C36-2 as a seamless loop: two turns, the roll stretched over the middle, and the last frame steps into frame 1 at whip speed.',
         loop=2, edge=8, roll=[(0.18, 0.0), (0.82, 360.0)], roll_end=360.0, h=[(0.5, 1.6)],
         rec=['Two turns at 3.4 deg/frame between the whips; the picture rolls 360 deg from f38 to f143; seamless loop']),
    dict(id='C36-4', title='Whip, Barrel Roll Lap, Seamless, Slow', machine=K, n=180, batch='C36i', base='C36-2',
         note='The seamless loop with one slower turn, so the roll has more room.',
         loop=1, edge=8, roll=[(0.18, 0.0), (0.82, 360.0)], roll_end=360.0, h=[(0.5, 1.6)],
         rec=['One turn at 1.3 deg/frame between the whips; the roll from f38 to f143; seamless loop']),
]

# ---------------------------------------------------------------------------------------------------- M: music
# looks for the set-ups (on top of the standard whip framing: d x the standard distance, h, lens, target, roll)
STD = {}
SIDE_HI = dict(h=1.8, d=0.9, lens=20.0)
TOP = dict(h=4.6, d=0.55, lens=22.0, t=(0.0, 0.0, 0.25))
FLOOR = dict(h=0.22, d=0.9, lens=18.0, t=(0.0, 0.0, 0.7))
HIGH34 = dict(h=2.8, d=1.0, lens=22.0, t=(0.0, 0.0, 0.4))
LONG = dict(h=1.3, d=1.65, lens=38.0)
DUTCH = dict(h=0.6, d=0.66, lens=16.0, roll=16.0)
DUTCH2 = dict(h=2.2, d=0.8, lens=18.0, roll=-14.0, t=(0.0, 0.0, 0.5))
CLOSE = dict(h=0.9, d=0.62, lens=18.0, t=(0.3, 0.0, 0.6))
WIDE = dict(h=3.0, d=1.05, lens=22.0, t=(0.0, 0.0, 0.6))


def _beats(bars, beats_per_bar=4, skip_downbeats=True, only=None):
    out = []
    for b in range(bars):
        for k in range(beats_per_bar):
            if only is not None and k not in only:
                continue
            if skip_downbeats and k == 0:
                continue
            out.append(4 * b + k)
    return out


MGROUPS = [
    ('M120', '120 bpm', 'Cuts and accents on a 4/4 beat at 120 bpm: a beat is 12 frames, a bar 48, and the 192 frames are four bars. Every cut lands on a beat frame, so the shot drops straight onto a 120 bpm track starting on a downbeat.'),
    ('M60', '60 bpm', 'At 60 bpm a beat is 24 frames, a bar 96, so the 192 frames are two bars: slower, bigger moves, cut on the bar, on the half bar or on every beat.'),
    ('M240', '240 bpm', 'At 240 bpm a beat is only 6 frames and a bar 24, so the 192 frames are eight bars: hard, fast cutting on the bar and on the half bar. 60, 120 and 240 are octaves of each other, so the same cut lengths in frames turn up at all three: 24 frames is a beat at 60, two beats at 120 and a bar at 240.'),
]

BEATS = [
    # 120 bpm: beat 12 f, bar 48 f
    dict(id='M120-1', title='120, Bar Cuts, Beat Punch', machine=S, n=192, bpm=120, batch='M120',
         note='A whip cut on every downbeat (four set-ups of a bar each) and a lens punch on beats 2, 3 and 4.',
         setups=[(48, dict(STD, wmid=1.2)), (48, dict(SIDE_HI, wmid=1.2)), (48, dict(TOP, wmid=1.2)), (48, dict(STD, wmid=1.2))],
         accents=[(b, 'punch', 0.16, 3.0) for b in _beats(4)],
         rec=['Cuts on f49, f97 and f145 (bars 2, 3 and 4); set-ups: standard, side 1.8 m, top 4.6 m, standard', 'Lens punch +16 % on beats 2, 3 and 4 of every bar: up in 1 frame, falling back over about 8']),
    dict(id='M120-2', title='120, Half-Bar Cuts, Off-Beat Punch', machine=K, n=192, batch='M120', bpm=120,
         note='A whip cut on beats 1 and 3 of every bar (eight set-ups of two beats) and a lens punch on beats 2 and 4, between the cuts.',
         setups=[(24, STD), (24, FLOOR), (24, HIGH34), (24, LONG), (24, DUTCH), (24, TOP), (24, CLOSE), (24, STD)],
         accents=[(b, 'punch', 0.14, 3.0) for b in range(1, 16, 2)],
         rec=['Cuts every 24 frames (beats 1 and 3): standard, floor, high three-quarter, 38 mm, Dutch, top, close, standard', 'Lens punch +14 % on beats 2 and 4']),
    dict(id='M120-3', title='120, Beat Snaps', machine=J, n=192, batch='M120', bpm=120,
         note='Two set-ups of two bars, cut on bar 3; inside each, the orbit snaps round on every beat and drifts between. The second opens high and settles down to the standard view by the whip out.',
         setups=[(96, dict(STD, wmid=0.4, snap=44.0, snap_beats=[1, 2, 3, 4, 5, 6])), (96, dict(HIGH34, wmid=0.4, snap=44.0, snap_beats=[1, 2, 3, 4, 5, 6], to=STD))],
         accents=[],
         rec=['Cut on f97 (bar 3)', 'A 44 deg snap on every beat in between (f13, f25 ... f73, then f109 ... f169), drifting at 0.4 deg/frame', 'The second set-up starts 2.8 m up on 22 mm and eases down to the standard framing by the last frame']),
    dict(id='M120-4', title='120, Bar Cuts, Push on 2 and 4', machine=K, n=192, batch='M120', bpm=120,
         note='A whip cut on every downbeat and a quick push in on the backbeat, beats 2 and 4, where the snare hits.',
         setups=[(48, dict(STD, wmid=1.0)), (48, dict(CLOSE, wmid=1.0)), (48, dict(WIDE, wmid=1.0)), (48, dict(STD, wmid=1.0))],
         accents=[(b, 'push', 0.14, 5.0) for b in _beats(4, only=(1, 3))],
         rec=['Cuts on f49, f97, f145', 'A push in of 14 % on beats 2 and 4 of every bar, easing back over about 10 frames']),
    # 60 bpm: beat 24 f, bar 96 f
    dict(id='M60-1', title='60, Bar Cut, Breathing Lens', machine=K, n=192, batch='M60', bpm=60,
         note='One cut on the downbeat of bar 2, and the lens breathes in on beats 2, 3 and 4: slow, heavy and smooth. The second set-up opens high and settles to the standard view by the whip out.',
         setups=[(96, dict(STD, wmid=1.35, attack=4.0)), (96, dict(HIGH34, wmid=1.35, attack=4.0, to=STD))],
         accents=[(b, 'punch', 0.1, 9.0) for b in _beats(2)],
         rec=['Cut on f97 (bar 2)', 'Lens +10 % on beats 2, 3 and 4: swelling over 4 frames into the beat, easing back over about 20; 1.35 deg/frame between the whips', 'The second set-up starts 2.8 m up and eases down to the standard framing by the last frame']),
    dict(id='M60-2', title='60, Half-Bar Cuts', machine=S, n=192, batch='M60', bpm=60,
         note='A whip cut on beats 1 and 3: four set-ups of two beats.',
         setups=[(48, dict(STD, wmid=1.0)), (48, dict(FLOOR, wmid=1.0)), (48, dict(DUTCH2, wmid=1.0)), (48, dict(STD, wmid=1.0))],
         accents=[],
         rec=['Cuts on f49, f97, f145 (beats 1 and 3): standard, floor, high Dutch, standard']),
    dict(id='M60-3', title='60, Beat Cuts', machine=J, n=192, batch='M60', bpm=60,
         note='A whip cut on every beat: eight set-ups of one beat each.',
         setups=[(24, STD), (24, HIGH34), (24, FLOOR), (24, LONG), (24, CLOSE), (24, TOP), (24, DUTCH), (24, STD)],
         accents=[],
         rec=['Cuts every 24 frames: standard, high three-quarter, floor, 38 mm, close, top, Dutch, standard']),
    dict(id='M60-4', title='60, Whip on the Beat', machine=S, n=192, batch='M60', bpm=60, kind='orbit',
         note='No cuts: one continuous orbit that whips past on every beat and slows between, with a lens punch on each downbeat; loops.',
         period=24, laps=2, a=0.72, punch=[(0, 0.12, 6.0), (4, 0.12, 6.0)], h=1.0, lens=24.0,
         rec=['Two laps; the orbit peaks at 1.7x its average speed exactly on every beat (every 24 frames) and slows to 0.3x between', 'Lens punch +12 % on the downbeats; loops']),
    # 240 bpm: beat 6 f, bar 24 f
    dict(id='M240-1', title='240, Bar Cuts, Half-Bar Push', machine=K, n=192, batch='M240', bpm=240,
         note='A whip cut on every downbeat (eight set-ups of one bar) and a quick push in on beat 3 of every bar.',
         setups=[(24, STD), (24, DUTCH), (24, TOP), (24, FLOOR), (24, HIGH34), (24, CLOSE), (24, LONG), (24, STD)],
         accents=[(4 * b + 2, 'push', 0.12, 3.0) for b in range(8)],
         rec=['Cuts every 24 frames (every bar): standard, Dutch, top, floor, high three-quarter, close, 38 mm, standard', 'A 12 % push in on beat 3 of every bar']),
    dict(id='M240-2', title='240, Two-Bar Cuts, Bar Punch', machine=S, n=192, batch='M240', bpm=240,
         note='A whip cut every two bars, and a lens punch on the downbeat of the bar in between.',
         setups=[(48, dict(STD, wmid=1.2)), (48, dict(FLOOR, wmid=1.2)), (48, dict(HIGH34, wmid=1.2)), (48, dict(STD, wmid=1.2))],
         accents=[(4 * b, 'punch', 0.18, 2.5) for b in (1, 3, 5, 7)],
         rec=['Cuts on f49, f97, f145 (every two bars)', 'Lens punch +18 % on the downbeats in between (f25, f73, f121, f169)']),
    dict(id='M240-3', title='240, Half-Bar Cuts', machine=J, n=192, batch='M240', bpm=240,
         note='A whip cut on beats 1 and 3 of every bar: sixteen set-ups of 12 frames, all whip.',
         setups=[(12, STD), (12, HIGH34), (12, FLOOR), (12, LONG), (12, CLOSE), (12, TOP), (12, DUTCH), (12, SIDE_HI),
                 (12, WIDE), (12, FLOOR), (12, DUTCH2), (12, HIGH34), (12, CLOSE), (12, LONG), (12, TOP), (12, STD)],
         accents=[],
         rec=['Cuts every 12 frames (beats 1 and 3): sixteen set-ups cycling through floor, high, close, 38 mm, top and Dutch views']),
    dict(id='M240-4', title='240, Whip on the Half Bar', machine=K, n=192, batch='M240', bpm=240, kind='orbit',
         note='No cuts: three laps that whip past every two beats and slow between; loops.',
         period=12, laps=3, a=0.7, punch=[], h=1.0, lens=24.0,
         rec=['Three laps; the orbit peaks at 1.7x its average speed on beats 1 and 3 of every bar (every 12 frames); loops']),
]

assert len({s['id'] for s in SPECS + BEATS}) == len(SPECS) + len(BEATS)
