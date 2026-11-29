"""Orbit presets: the orbit camera going all the way round the visualizers, on the song's bars.

  360° in 4 / 8 / 16 / 32 bars   a steady turn: one full circle every N bars, linear in beats within a bar, so every
                                 turn starts on a downbeat, through tempo changes and a tempo map's 5/4 and 7/8 bars
                                 (the rig's own driver: angle = 360° x bars / N, on the baked 'bar' channel)
  Follows the song (auto)        the speed follows the arrangement: calm in the intro, breaks and the outro, medium in
                                 the verses and grooves, speeding up through a build, fastest in the drop. Speed changes
                                 are smooth (a smoothstep ramp centred on the section line, so the turn neither jumps
                                 nor drifts), and every section starts on a quarter turn: the camera is square to the
                                 stage on each section's downbeat, and facing it head-on when a drop hits. The turn
                                 is baked per frame into MX_CamCtrl["orbit_phase"] (revolutions); the rig's mode 4
                                 reads it. It is baked again when the tempo, bar 1 or the sections change.
                                 With the song's Feel-based timing on (songfeel.py), each section's speed comes from
                                 its intensity instead of its label (Calm at 0.2, Verses at 0.5, Drop at 0.85,
                                 eased between) times its feel: a half-time breakdown turns half as fast.
  The Look's own                 back to the swing the Look set up.

Everything is keyed on the camera rig, so it plays, scrubs and renders exactly.
"""
import json
import math

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from . import bake, transport

CTRL = 'MX_CamCtrl'
PHASE = 'orbit_phase'
SAVED = 'mx_orbit_look'
PRESETS = [('LOOK', "The Look's own", "The orbit the Look set up (a swing, or the Look's own turn)"),
           ('L4', '360° in 4 bars', 'A full turn every 4 bars, steady, on the beat'),
           ('L8', '360° in 8 bars', 'A full turn every 8 bars, steady, on the beat'),
           ('L16', '360° in 16 bars', 'A full turn every 16 bars, steady, on the beat'),
           ('L32', '360° in 32 bars', 'A full turn every 32 bars, steady, on the beat'),
           ('AUTO', '360° following the song', 'Calm in the intro and breaks, faster in the verses, speeding up '
                                                'through builds, fastest in the drop: smooth speed changes, every '
                                                'section starting on a quarter turn, head-on when a drop hits')]
BARS = {'L4': 4, 'L8': 8, 'L16': 16, 'L32': 32}
CALM = ('Intro', 'Break', 'Outro')
FAST = ('Drop',)


def ctrl():
    return bpy.data.objects.get(CTRL)


def preset(scene):
    st = getattr(scene, 'mixxer_orbit', None)
    return st.preset if st is not None else 'LOOK'


# ====================================================================================== the speed curve
def _smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def _label(s):
    lab = (s.get('label') or '').title()
    if s.get('drop_start') or lab == 'Drop':
        return 'Drop'
    return lab


def speed_plan(sections, bpb, calm, main, drop, ramp, front=True, x_end=None, dx=1.0 / 32.0, speeds=None):
    """sections: [(start beat, label)] in order. Returns (xs, phase): a fine beat grid and the orbit's turn (in
    revolutions) at each of its points. (Mixxer plans it in bars: positions in bars, bpb 1, ramp in bars.)
    speeds: a speed (revolutions per beat) for each section instead of its label's (Feel-based timing:
    feel_speeds); a build still speeds up from its own speed toward the next section's.

    Speeds are revolutions per beat (1 / (beats per bar x bars per turn)); a build ramps from the main speed to the
    drop speed. Each change between sections is a smoothstep ramp centred on the section line, `ramp` beats wide (at
    most half of either section): centred, it adds as much turn before the line as it takes after, so the turn at the
    end of the ramp is the same as with a hard switch. Then every section start is pulled onto a quarter turn (a
    drop onto a whole turn: the front) by a small cosine bump of extra speed spread over the section before it,
    which never makes the camera stop or turn back."""
    r_calm, r_main, r_drop = (1.0 / (bpb * max(1.0, b)) for b in (calm, main, drop))
    if not sections:
        sections = [(0.0, 'Main')]
    xs0 = [float(x) for x, _ in sections]
    x_lo = min(0.0, xs0[0]) - 2.0 * bpb
    x_hi = max(xs0[-1] + 8.0 * bpb, float(x_end) if x_end is not None else xs0[-1] + 8.0 * bpb)
    xs = np.arange(x_lo, x_hi + dx, dx)
    w = np.full(len(xs), r_calm)
    bounds = xs0 + [x_hi]
    labels = [lab for _, lab in sections]

    def base(lab):
        return r_drop if lab in FAST else r_calm if lab in CALM else r_main
    sp = list(speeds) if speeds is not None and len(speeds) == len(labels) else None
    for i, lab in enumerate(labels):
        a, b = bounds[i], bounds[i + 1]
        m = (xs >= a) & (xs < b)
        if sp is not None:
            if lab == 'Build':                    # from its own speed up toward the next section's
                end = sp[i + 1] if i + 1 < len(sp) else sp[i]
                u = (xs[m] - a) / max(b - a, 1e-6)
                w[m] = sp[i] + (max(end, sp[i]) - sp[i]) * _smooth(u)
            else:
                w[m] = sp[i]
        elif lab == 'Build':                      # accelerate through the build, toward the drop speed
            nxt = labels[i + 1] if i + 1 < len(labels) else 'Main'
            end = r_drop if nxt in FAST else r_main
            u = (xs[m] - a) / max(b - a, 1e-6)
            w[m] = r_main + (max(end, r_main) - r_main) * _smooth(u)
        else:
            w[m] = base(lab)
    # smooth every jump: a centred ramp, as wide as `ramp` beats (at most half of either side's length)
    lens = np.diff(np.array(bounds + [x_hi]))
    for i in range(1, len(xs0)):
        b = xs0[i]
        half = 0.5 * min(float(ramp), 0.5 * lens[i - 1], 0.5 * (bounds[i + 1] - b))
        if half <= dx:
            continue
        j0 = np.searchsorted(xs, b - half)
        j1 = np.searchsorted(xs, b + half)
        left, right = w[max(j0 - 1, 0)], w[min(j1, len(w) - 1)]
        u = (xs[j0:j1] - (b - half)) / (2.0 * half)
        w[j0:j1] = left + (right - left) * _smooth(u)
    phi = np.concatenate([[0.0], np.cumsum(0.5 * (w[1:] + w[:-1]) * dx)])
    # quarter turns on the section lines (a drop: the front)
    idx = [int(np.searchsorted(xs, x)) for x in xs0]
    base_phi = phi.copy()
    p_prev = float(phi[idx[0]])
    p_prev = math.ceil(p_prev * 4.0 - 1e-9) / 4.0
    extra = np.zeros(len(xs))
    targets = [p_prev]
    for k in range(1, len(idx)):
        i0, i1 = idx[k - 1], idx[k]
        R = float(base_phi[i1] - base_phi[i0])
        want = targets[-1] + R
        L = xs[i1] - xs[i0]
        if L < 2.0 * bpb:                         # under two bars: too short to pull onto the grid smoothly
            targets.append(want)
            continue
        lo = math.floor(want * 4.0 + 1e-9) / 4.0
        hi = lo + 0.25
        # the nearer quarter turn, unless reaching it would slow the camera below 60 % (never stop, never back up)
        tgt = lo if (want - lo) <= (hi - want) and (lo - targets[-1]) >= 0.6 * R else hi
        if front and labels[k] in FAST:           # a drop: the front, if that is at most a little more turn
            full = math.ceil(want - 1e-9)
            if full - want <= max(0.75, 1.5 * R):
                tgt = float(full)
        delta = tgt - want
        if L > 0:
            u = (xs[i0:i1] - xs[i0]) / L
            bump = (1.0 - np.cos(2.0 * math.pi * u)) / L * delta
            extra[i0:i1] += bump
        targets.append(tgt)
    w2 = w + extra
    phi = np.concatenate([[0.0], np.cumsum(0.5 * (w2[1:] + w2[:-1]) * dx)])
    # start the first section on its quarter turn
    phi += targets[0] - float(phi[idx[0]])
    return xs, phi


def _sections(scene, full=False):
    """[(start bar position, label)] of the song's sections (full: with the section itself as a third item)."""
    info = transport.song(scene)
    out = []
    for s in info.get('sections', []):
        if s.get('end', 0) <= s.get('start', 0):
            continue
        out.append((transport.bar_position(scene, float(s['start'])), _label(s), s))
    out.sort(key=lambda x: x[0])
    return out if full else [(x, lab) for x, lab, _s in out]


FEEL_AT = (0.2, 0.5, 0.85)         # intensity of the Calm, Verses and Drop speeds (Feel-based timing)


def feel_bars(intensity, calm, main, drop):
    """Bars for a full turn at an intensity: Calm at 0.2 or less, Verses at 0.5, Drop at 0.85 or more, eased in
    between (on a log scale: 8 to 4 bars is as big a step as 16 to 8)."""
    lg = [math.log2(max(1.0, float(b))) for b in (calm, main, drop)]
    return 2.0 ** float(np.interp(float(intensity), FEEL_AT, lg))


def feel_speeds(scene, secs, calm, main, drop, q=1):
    """Each section's speed (revolutions per bar) with Feel-based timing: from its intensity between your Calm,
    Verses and Drop bars, times its feel (half time: half as fast)."""
    from . import songfeel
    out = []
    for _x, _lab, s in secs:
        f, inten = songfeel.section_feel(scene, s)
        out.append(f / (q * feel_bars(inten, calm, main, drop)))
    return out


def _bar_curve(scene, t):
    """Bar positions at times t (the tempo map's bars; one call for all frames)."""
    g = transport.grid_cache(scene)
    if len(g['bt']) >= 2 and not scene.get('mx_live'):
        from .engine import tempomap
        return tempomap.at_times(np.asarray(t, dtype=np.float64), g['bt'], g['pos'])
    return np.array([transport.bar_position(scene, float(x)) for x in t])


def phase_curve(scene):
    """(frames, revolutions) of the auto orbit for the whole song, planned in bars: speeds are turns per bar, the
    ramps between sections as long as `ramp_beats` beats at the song's usual bar length, so each section starts on
    a quarter turn whatever its time signature."""
    st = scene.mixxer_orbit
    info = transport.song(scene)
    fps = transport.fps(scene)
    n = int(info.get('n_frames') or (scene.frame_end - scene.frame_start + 1))
    start = transport.start_frame(scene)
    t_end = (np.arange(n) + 0.999) / fps
    bars = _bar_curve(scene, t_end)
    full = _sections(scene, full=True)
    secs = [(x, lab) for x, lab, _s in full]
    q = max(1, transport.bpb(scene))
    speeds = None
    from . import songfeel
    if songfeel.timing_on(scene) and songfeel.measured(scene):
        speeds = feel_speeds(scene, full, st.calm_bars, st.main_bars, st.drop_bars)
    xs, phi = speed_plan(secs, 1, st.calm_bars, st.main_bars, st.drop_bars, st.ramp_beats / float(q),
                         st.front_on_drop, x_end=float(bars[-1]) if len(bars) else None, dx=1.0 / (32.0 * q),
                         speeds=speeds)
    ph = np.interp(bars, xs, phi)
    return np.arange(n, dtype=np.float64) + start, ph


# ====================================================================================== applying a preset
def _save_look(c):
    if SAVED not in c.keys():
        c[SAVED] = json.dumps({k: float(c[k]) for k in ('mode', 'orbit_range', 'bars_per_orbit') if k in c.keys()})


def _restore_look(c):
    raw = c.get(SAVED)
    if not raw:
        return
    try:
        for k, v in json.loads(raw).items():
            c[k] = int(v) if k == 'mode' else v
    except Exception:
        pass
    del c[SAVED]


def _drop_phase(c):
    try:
        fcs = bake._fcurves(c)
        fc = fcs.find('["%s"]' % PHASE)
        if fc is not None:
            fcs.remove(fc)
    except Exception:
        pass


def bake_phase(scene):
    c = ctrl()
    if c is None or not transport.song(scene):
        return False
    if scene.get('mx_live'):           # live mode turns it frame by frame (live.py)
        _drop_phase(c)
        return False
    frames, ph = phase_curve(scene)
    if PHASE not in c.keys():
        c[PHASE] = 0.0
    bake._key_channel(bake._fcurves(c), '["%s"]' % PHASE, frames.astype(np.float32), ph.astype(np.float32))
    c.update_tag()
    return True


def apply(scene):
    """Put the rig on the scene's orbit preset."""
    c = ctrl()
    if c is None:
        return False
    from .viz import scene as stage
    stage.pivot_driver(c)
    p = preset(scene)
    if p == 'LOOK':
        _drop_phase(c)
        _restore_look(c)
    else:
        _save_look(c)
        c['orbit_range'] = 360.0
        if p in BARS:
            _drop_phase(c)
            c['bars_per_orbit'] = float(BARS[p])
            if int(c.get('mode', 0)) in (0, 4):
                c['mode'] = 0
        else:
            bake_phase(scene)
            if int(c.get('mode', 0)) in (0, 4):
                c['mode'] = 4
    try:
        scene.mixxer['cam_mode'] = 0 if int(c.get('mode', 0)) in (0, 4) else int(c['mode'])
    except Exception:
        pass
    c.update_tag()
    return True


def refresh(scene):
    """After the tempo, bar 1 or the sections changed: bake the auto orbit again."""
    if preset(scene) == 'AUTO':
        bake_phase(scene)


def after_look(scene):
    """A Look (or a new stage) just set the rig's own framing: that is the Look's orbit from now on, and the
    preset goes back on top of it."""
    c = ctrl()
    if c is None:
        return
    if SAVED in c.keys():
        del c[SAVED]
    if preset(scene) != 'LOOK':
        apply(scene)


def after_song(scene):
    """A song was (re)analysed: its beats and sections are new."""
    if preset(scene) != 'LOOK':
        apply(scene)


def orbit_mode(scene):
    """The rig's mode for 'Orbit' in the camera buttons: 4 when the auto orbit is on."""
    return 4 if preset(scene) == 'AUTO' else 0


def _upd(self, context):
    apply(context.scene)


def _upd_bake(self, context):
    if self.preset == 'AUTO':
        bake_phase(context.scene)


class MixxerOrbit(bpy.types.PropertyGroup):
    preset: EnumProperty(name='Orbit', items=PRESETS, default='LOOK', update=_upd)
    drop_bars: IntProperty(name='Drop', default=4, min=1, max=64, update=_upd_bake,
                           description='Bars for a full turn in the drop')
    main_bars: IntProperty(name='Verses', default=8, min=1, max=64, update=_upd_bake,
                           description='Bars for a full turn in the verses, grooves and main parts')
    calm_bars: IntProperty(name='Calm', default=16, min=1, max=128, update=_upd_bake,
                           description='Bars for a full turn in the intro, breaks and outro')
    ramp_beats: FloatProperty(name='Speed changes over', default=8.0, min=0.0, max=32.0, update=_upd_bake,
                              description='Beats over which the speed eases from one section to the next '
                                          '(centred on the section line)')
    front_on_drop: BoolProperty(name='Front view on each drop', default=True, update=_upd_bake,
                                description='The turn is timed so the camera faces the stage head-on when a '
                                            'drop hits')


def draw(layout, context):
    sc = context.scene
    st = sc.mixxer_orbit
    col = layout.column(align=True)
    col.prop(st, 'preset', text='Orbit')
    if st.preset == 'AUTO':
        box = layout.box()
        c = box.column(align=True)
        c.label(text='Bars for a full turn', icon='DRIVER_DISTANCE')
        row = c.row(align=True)
        row.prop(st, 'calm_bars')
        row.prop(st, 'main_bars')
        row.prop(st, 'drop_bars')
        c.prop(st, 'ramp_beats')
        from . import songfeel
        if not sc.get('mx_live') and songfeel.timing_on(sc):
            box.label(text='Feel-based timing: each section between these by its intensity, x its feel',
                      icon='SORTTIME')
        if sc.get('mx_live'):
            box.label(text='Live: the speed follows the energy and the drops as they come', icon='INFO')
        else:
            c.prop(st, 'front_on_drop')
            if not transport.song(sc).get('sections'):
                box.label(text='No sections yet: one speed', icon='INFO')
    elif st.preset in BARS:
        cc = ctrl()
        if cc is not None and int(cc.get('mode', 0)) not in (0, 4):
            layout.label(text='The camera is not on Orbit: pick Orbit above', icon='INFO')


CLASSES = [MixxerOrbit]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_orbit = bpy.props.PointerProperty(type=MixxerOrbit)


def unregister():
    try:
        del bpy.types.Scene.mixxer_orbit
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
