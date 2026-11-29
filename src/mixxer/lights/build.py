"""The lights in Blender, from the Lights track's blocks: each block's plan from the Beat Lights engine (its bars' beat
grid on the song's own clock, the song's stems, its pace, trigger and energy), every block on one flash cap (accent
templates first, then kits, then the rest, through one shared `taken` set), blocks that play at the same time merged
like a kit's parts (merge(): accents duck the rest, a shared rig keeps the brighter light), then per light a level
keyed per frame with Constant keys a quarter frame early, and one simple driver: energy = level x its full power x
Light Power (x the followed channel). Nothing runs at render time.

  level      mx_lev on each light = the plan's level x its gain x the block's power (only where the value changes)
  reach      the light's custom distance: its whole reach while it's on, 0 while it's off (EEVEE skips it, so the
             lights that are off cost nothing while playing; a lit one looks exactly the same)
  colour     the light's colour keyed where a block of another colour starts (two at once: the higher line's)
  pivot      the turning rigs' empty turns to the camera's angle on big hits and beats
  house      while a block's template has no ring, the ring's carriers stay at 24 % (the subject stays readable)
  shadows    on, except while the song plays (shadows()); EEVEE's shadow pool at 2 GB while there are light blocks
             (pool_up / pool_back)

Every change to the blocks re-keys the lights a moment later (schedule), so dragging stays smooth; a change to the
cameras (their angles, cuts, the subject) re-keys them too (after_cameras). Without the engine nothing is keyed.
"""
import json
import math
import time

import bpy
import numpy as np

from . import layout as LY
from . import rigs as RG
from . import song as SG

STATUS = {'text': ''}
DELAY = 0.25
EARLY = 0.25                    # frames: keys this much before their frame (half of Mixxer's 0.5 shutter)
SEED = 7
ACCENTS = ('L16', 'L17', 'L18', 'L19')
_PENDING = {'scenes': set()}
HITS = 'mx_lights_hits'         # scene key: each block's hits from the last keying (kept with the file and its undo)
_HITS = {'raw': None, 'v': {}}


def engine():
    from . import catalog
    return catalog.engine()


# ====================================================================================== what a block does
_PACE = {}


def pace_of(scene, it):
    """The pace a block runs at: its own (60, 120, 240), or on Auto the music's pace over its bars
    (sectioncams.pace_at: calm, medium, fast -> 60, 120, 240; looked up again after two seconds: the track asks on
    every redraw)."""
    if it.pace != 'AUTO':
        try:
            return int(it.pace)
        except ValueError:
            return 120
    key = (scene.name, int(it.uid), round(float(it.b0), 4), round(float(it.b1), 4))
    now = time.time()
    c = _PACE.get(key)
    if c is not None and now - c[0] < 2.0:
        return c[1]
    from .. import sectioncams as SCM
    try:
        v = (60, 120, 240)[max(0, min(2, int(SCM.pace_at(scene, float(it.b0), float(it.b1)))))]
    except Exception:
        v = 120
    if len(_PACE) > 2000:
        _PACE.clear()
    _PACE[key] = (now, v)
    return v


def takes_trigger(code):
    """Whether a template's steps can come from a trigger (the grid templates)."""
    BL = engine()
    return BL is not None and code in getattr(BL, 'EVENTS_OK', ())


TRIGGER_WORDS = {'KICK': 'kick', 'SNARE': 'snare', 'HATS': 'hi-hats', 'TOMS': 'toms', 'CYMBALS': 'cymbals',
                 'BASS': 'bass', 'GUITAR': 'guitar', 'KEYS': 'keys', 'OTHER': 'other stem'}


def missing_note(scene, it):
    """The Inspector's note when the song lacks what this block listens to ('' when it has it)."""
    if it.trigger != 'OWN' and takes_trigger(it.code):
        if it.trigger == 'CAMERA':
            runs = str(scene.get('mx_shot_runs', '[]') or '[]').strip()
            return '' if runs not in ('[]', '') else 'No cameras on the bars yet: on the beat'
        ok = SG.has(scene, 'bass') if it.trigger == 'BASS' else bool(SG._hits(scene, SG.TRIGGER_CHANNEL.get(
            it.trigger, '')))
        return '' if ok else 'No %s in this song: on the beat' % TRIGGER_WORDS.get(it.trigger, it.trigger.lower())
    miss = SG.missing(scene, it.code)
    if not miss:
        return ''
    if it.code in SG.NO_FALLBACK:
        return 'No %s in this song: these lights stay off' % ' or '.join(miss)
    split = [m for m in miss if m in ('toms', 'cymbals')]          # (Split Drums finds them; nothing stands in)
    beat = [m for m in miss if m not in split]
    out = []
    if beat:
        out.append('No %s in this song: on the beat' % ', '.join(beat))
    if split:
        out.append('no %s (Split Drums finds them)' % ' or '.join(split) if out else
                   'No %s in this song (Split Drums finds them)' % ' or '.join(split))
    return '; '.join(out)


def hits_by_block(scene):
    """{block uid: [(scene frame, 'big' | 'small')]} from the last time the lights were keyed (the track's ticks)."""
    raw = scene.get(HITS)
    if not raw:
        return {}
    if _HITS['raw'] != raw:
        try:
            d = json.loads(raw)
            v = {int(k): [(int(f), 'big' if b else 'small') for f, b in hs] for k, hs in d.items()}
        except Exception:
            v = {}
        _HITS.update(raw=raw, v=v)
    return _HITS['v']


def _keep_hits(scene, hits):
    raw = json.dumps({str(u): [[int(f), 1 if str(k).startswith('big') else 0] for f, k in hs]
                      for u, hs in hits.items()}, separators=(',', ':'))
    if scene.get(HITS) != raw:
        scene[HITS] = raw


def camera_events(scene):
    """The Camera's Hits [(t, strength)]: the cameras' cuts at full (the starts of the runs, Drum Cam's among them),
    and the music shots' own beats and the BPM Cameras' cuts and hits where their camera is on (shot_beat_events),
    frames turned back into seconds."""
    from .. import sectioncams as SCM, transport
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return []
    sf, fps = transport.start_frame(scene), transport.fps(scene)
    try:
        runs = json.loads(scene.get('mx_shot_runs', '[]') or '[]')
    except Exception:
        runs = []
    ev = {}
    for r in runs:
        ev[round((float(r[0]) - sf) / fps, 6)] = 1.0
    try:
        G = SCM.grid(scene)
        vis = {}
        for a, e, u in SCM.resolve(scene):
            vis.setdefault(u, []).append(SCM._seg_frames(scene, G, a, e))
        for it in st.blocks:
            segs = vis.get(it.uid)
            if not segs or it.drum or it.empty or not (it.shot or it.bpmcam):
                continue
            for f, w in SCM.shot_beat_events(scene, it, G):
                if any(F0 - 0.5 <= f <= F1 + 0.5 for F0, F1 in segs):
                    t = round((float(f) - sf) / fps, 6)
                    ev[t] = max(ev.get(t, 0.0), float(w))
    except Exception as e:
        print('Mixxer lights: the cameras\' beats:', e)
    return sorted(ev.items())


# ====================================================================================== keeping up
HOLD = {'on': False}            # (many edits in a row: key once afterwards)


def schedule(scene):
    """Re-key the lights a moment after the last change (a drag sends many); at once in the background."""
    if engine() is None:
        STATUS['text'] = 'The lights engine is missing from this build'
        return
    if HOLD['on']:
        return
    if bpy.app.background:
        apply(scene)
        return
    _PENDING['scenes'].add(scene.name)
    if not bpy.app.timers.is_registered(_run):
        bpy.app.timers.register(_run, first_interval=DELAY)


def _run():
    names, _PENDING['scenes'] = _PENDING['scenes'], set()
    for name in names:
        sc = bpy.data.scenes.get(name)
        if sc is not None:
            try:
                apply(sc)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print('Mixxer lights:', e)
    return None


def after_cameras(scene):
    """The cameras changed (their angles, their cuts, the subject): the lights follow."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is None:
        return
    if not len(lt.blocks):
        if RG.collection() is not None:
            remove(scene)
        return
    schedule(scene)


@bpy.app.handlers.persistent
def _on_undo(*_a):
    """Undo or redo: the blocks are as they were; their lights follow (a re-key comes a moment after an edit, so an
    undo step can hold the keys from before it)."""
    for sc in bpy.data.scenes:
        lt = getattr(sc, 'mixxer_lights', None)
        if lt is not None and (len(lt.blocks) or RG.collection() is not None):
            schedule(sc)


# ====================================================================================== shadows while playing
def _playing():
    wm = getattr(bpy.context, 'window_manager', None)
    try:
        return bool(wm) and any(w.screen is not None and w.screen.is_animation_playing for w in wm.windows)
    except Exception:
        return False


def shadows(on):
    """The lights' shadows on, or off while the song plays: the visualizers change every frame, so EEVEE draws every
    lit light's shadows again each frame, which slows playback (with Visual FX on most). Stopped, scrubbing and
    rendering (a render stops playback first) they're on, and a file is always saved with them on."""
    for o in RG.objects():
        if o.type == 'LIGHT' and o.data.use_shadow != on:
            o.data.use_shadow = on


@bpy.app.handlers.persistent
def _on_play(*_a):
    shadows(False)


@bpy.app.handlers.persistent
def _on_stop(*_a):
    shadows(True)


@bpy.app.handlers.persistent
def _on_save_post(*_a):
    if _playing():
        shadows(False)


HANDLERS = (('undo_post', _on_undo), ('redo_post', _on_undo), ('animation_playback_pre', _on_play),
            ('animation_playback_post', _on_stop), ('save_pre', _on_stop), ('save_post', _on_save_post),
            ('load_post', _on_stop))


def register():
    for name, fn in HANDLERS:
        lst = getattr(bpy.app.handlers, name, None)
        if lst is not None and fn not in lst:
            lst.append(fn)


def unregister():
    for name, fn in HANDLERS:
        lst = getattr(bpy.app.handlers, name, None)
        if lst is not None and fn in lst:
            lst.remove(fn)
    if bpy.app.timers.is_registered(_run):
        bpy.app.timers.unregister(_run)


# ====================================================================================== EEVEE's shadow pool
POOL = 'mx_lights_pool'          # scene key: the shadow pool the scene had before the lights raised it
BIG_POOL = '2048'                # MB


def pool_up(scene):
    """With light blocks, EEVEE's shadow pool at 2 GB: several kits at once (or a kit at 3840 x 2160) need more than
    the usual 512 MB, and a frame that runs out renders too dark (shadows and light go missing). Only upward, and
    once: a pool you set yourself afterwards stays as you set it."""
    ee = getattr(scene, 'eevee', None)
    if ee is None or POOL in scene.keys():
        return
    items = [i.identifier for i in ee.bl_rna.properties['shadow_pool_size'].enum_items]
    was = ee.shadow_pool_size
    if BIG_POOL not in items or was not in items or items.index(was) >= items.index(BIG_POOL):
        scene[POOL] = ''                               # (big enough already: nothing to give back)
        return
    scene[POOL] = was
    ee.shadow_pool_size = BIG_POOL


def pool_back(scene):
    """No light blocks left: the pool the scene had before, unless you changed it since."""
    if POOL not in scene.keys():
        return
    was = scene[POOL]
    del scene[POOL]
    ee = getattr(scene, 'eevee', None)
    if was and ee is not None and ee.shadow_pool_size == BIG_POOL:
        try:
            ee.shadow_pool_size = was
        except Exception:
            pass


def after_song(scene):
    """A new analysis, tempo or bar 1: the blocks stay on their bars and the keys follow the new grid."""
    after_cameras(scene)


def remove(scene):
    """The lights go (their blocks stay): the collection, the pivots, keys and drivers; the shadow pool as it was."""
    RG.remove_all(scene)
    if HITS in scene.keys():
        del scene[HITS]
    pool_back(scene)


# ====================================================================================== building
def _order(BL, it):
    """Accent templates first, then kits, then the rest (each in time order): they share the flash cap in that
    order."""
    c = it.code
    return (0 if c in ACCENTS else 1 if c in BL.KITS else 2, float(it.b0), int(it.uid))


def _block_plan(BL, scene, it, f0, f1, az, taken, cam_ev):
    """The engine's plan for one block over frame indices 0..f1-1 (only its own frames kept), or None."""
    from .. import sectioncams as SCM, transport
    times, downs = SG.block_beats(scene, it.b0, it.b1)
    if len(times) < 2:
        return None, ''
    t0, t1 = SCM.bar_time(scene, it.b0), SCM.bar_time(scene, it.b1)
    if it.code in SG.NO_FALLBACK and SG.missing(scene, it.code):
        return None, 'off'
    grid = BL.Grid.from_beats(times, downbeats=downs, beats_per_bar=int(transport.bpb(scene)))
    stems, fell = SG.stems_for(scene, it.code, it.b0, it.b1, times, downs, f1)
    events = None
    if it.trigger != 'OWN' and it.code in getattr(BL, 'EVENTS_OK', ()):
        src = cam_ev if it.trigger == 'CAMERA' else (SG.trigger_events(scene, it.trigger) or [])
        events = SG.clip(src, t0, t1) or None
    over = {}
    if it.code == 'L6' and pace_of(scene, it) in (120, 240):
        over['depth'] = 0.6                  # the approved variant (the full flutter failed the flash meter)
    tk = set(taken)
    plan = BL.build(it.code, grid, pace=pace_of(scene, it), n=f1, fps=float(transport.fps(scene)), stems=stems,
                    cam_az=az[:f1], seed=SEED, taken=tk, energy=float(it.energy), events=events, **over)
    taken |= {f for f in tk if f0 <= f < f1}
    return plan, ', '.join(fell)


def _pad(plan, f0, f1, N):
    """The plan on the song's frames 0..N-1: its levels only on the block's own frames f0..f1-1."""
    lev = {}
    for rig, v in plan.levels.items():
        a = np.zeros((v.shape[0], N))
        a[:, f0:f1] = v[:, f0:min(f1, v.shape[1])]
        lev[rig] = a
    plan.levels = lev
    plan.n = N
    plan.hits = [(f, k) for f, k in plan.hits if f0 <= f < f1]
    return plan


def _clusters(spans):
    """Blocks that play at the same time, as groups ([[uid]], each in the order given)."""
    out, cur, end = [], [], -1
    for uid, (f0, f1) in sorted(spans, key=lambda x: x[1][0]):
        if cur and f0 >= end:
            out.append(cur)
            cur, end = [], -1
        cur.append(uid)
        end = max(end, f1)
    if cur:
        out.append(cur)
    return out


def apply(scene):
    """Key every light block's lights. -> how many blocks lit."""
    BL = engine()
    lt = getattr(scene, 'mixxer_lights', None)
    if BL is None or lt is None:
        return 0
    from .. import sectioncams as SCM, transport
    from . import blocks as LB
    LB.power_keys(scene, redraw=False)
    if not scene.get('mixxer_song') or scene.get('mx_live') or not len(lt.blocks):
        remove(scene)
        STATUS['text'] = ''
        return 0
    sf = transport.start_frame(scene)
    muted = LB.muted_lines(scene)                # (muted lines, and the lines of muted groups)
    line_at = {ln.uid: i for i, ln in enumerate(lt.lines)}
    known = set(BL.CATALOG) | set(BL.KITS)
    items, spans = [], {}
    for it in lt.blocks:
        if it.line in muted or it.code not in known:
            continue
        f0, f1 = SG.block_span(scene, it.b0, it.b1)
        if f1 > f0:
            items.append(it)
            spans[it.uid] = (f0, f1)
    if not items:
        remove(scene)
        return 0
    N = max(f1 for f0, f1 in spans.values()) + 1
    base, heading, size = SCM.subject(scene)
    az = SCM.camera_azimuths(scene, np.arange(sf, sf + N), None, base, heading)
    cam_ev = camera_events(scene) if any(it.trigger == 'CAMERA' for it in items) else []
    taken = set()
    plans, hits = {}, {}
    for it in sorted(items, key=lambda x: _order(BL, x)):
        f0, f1 = spans[it.uid]
        try:
            plan, _fell = _block_plan(BL, scene, it, f0, f1, az, taken, cam_ev)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print('Mixxer lights: block', it.uid, it.code, e)
            plan = None
        if plan is None:
            continue
        plan = _pad(plan, f0, f1, N)
        plan.gains = {rig: float(g) * float(it.power) for rig, g in plan.gains.items()}
        plans[it.uid] = (it, plan)
        hits[it.uid] = [(sf + f, k) for f, k in plan.hits]
    # blocks playing at the same time merge like a kit's parts; the rest stand alone
    eff = {}                                   # rig -> (lights, N): level x gain x power
    order = {u: k for k, u in enumerate(u for u in sorted(plans, key=lambda u: _order(BL, plans[u][0])))}
    for group in _clusters([(u, spans[u]) for u in plans]):
        group = sorted(group, key=lambda u: order[u])
        if len(group) == 1:
            pl = plans[group[0]][1]
            parts = {rig: (v, pl.gains.get(rig, 1.0)) for rig, v in pl.levels.items()}
        else:
            m = BL.merge([(plans[u][0].code, plans[u][1]) for u in group], 'lights')
            parts = {rig: (v, m.gains.get(rig, 1.0)) for rig, v in m.levels.items()}
        for rig, (v, g) in parts.items():
            a = v * g
            eff[rig] = a if rig not in eff else np.maximum(eff[rig], a)
    # the house base: the ring's carriers at 24 % while a block's template has no ring
    rv = BL.review_rigs(cam_az=0.0)
    car = LY.carriers(rv['RING'])
    hb = LY.HOUSE_BASE * len(rv['RING']) / max(1, len(car))
    for u, (it, pl) in plans.items():
        if {'RING', 'RING_HAZE'} & set(pl.levels):
            continue
        f0, f1 = spans[u]
        if 'RING' not in eff:
            eff['RING'] = np.zeros((len(rv['RING']), N))
        for i in car:
            eff['RING'][i, f0:f1] = np.maximum(eff['RING'][i, f0:f1], hb * min(1.0, float(it.power)))
    if not eff:
        remove(scene)
        _keep_hits(scene, hits)
        return 0
    made = RG.ensure(scene, set(eff), base, heading, size)
    _key_levels(scene, made, eff, sf, LY.cutoff(size))
    _key_colours(scene, made, plans, spans, line_at, sf)
    _key_pivots(scene, made, plans, spans, az, heading, sf)
    _drivers(scene, made)
    _keep_hits(scene, hits)
    pool_up(scene)
    shadows(not _playing())
    STATUS['text'] = ''
    try:
        scene.frame_set(scene.frame_current)
    except Exception:
        pass
    return len(plans)


# ====================================================================================== keys
def _fcurve_keys(idb, path, cols, times):
    """Fresh Constant keys on idb.path (one F-curve per column of cols)."""
    from .. import sectioncams as SCM
    SCM._fcurve_keys(idb, path, cols, times, [True] * len(times))


def _changes(v):
    """Indices where a per-frame value changes (the first frame too)."""
    ch = np.ones(len(v), dtype=bool)
    ch[1:] = np.abs(v[1:] - v[:-1]) > 1e-7
    return np.nonzero(ch)[0]


def _key_levels(scene, made, eff, sf, reach):
    for rig, objs in made.items():
        lev = eff.get(rig)
        for j, o in enumerate(objs):
            v = lev[j] if lev is not None and j < len(lev) else np.zeros(1)
            v = np.round(np.asarray(v, dtype=np.float64), 5)
            idx = _changes(v)
            if 'mx_lev' not in o.keys():
                o['mx_lev'] = 0.0
            _fcurve_keys(o, '["mx_lev"]', v[idx], (sf + idx - EARLY).astype(np.float64))
            ic, rv = LY.reach_keys(v, reach)
            _fcurve_keys(o.data, 'cutoff_distance', rv, (sf + ic - EARLY).astype(np.float64))


def _key_colours(scene, made, plans, spans, line_at, sf):
    """Each rig's colour: a block's own where it lights the rig (two at once: the higher line's), keyed where it
    changes."""
    WHITE = (1.0, 0.98, 0.95)
    for rig, objs in made.items():
        segs = sorted((spans[u][0], spans[u][1], line_at.get(it.line, 0), tuple(it.color))
                      for u, (it, pl) in plans.items() if rig in pl.levels)
        bounds = sorted({0} | {a for a, e, _l, _c in segs} | {e for a, e, _l, _c in segs})
        times, cols, last = [], [], None
        for b in bounds:
            on = [s for s in segs if s[0] <= b < s[1]]
            if not on:
                continue
            col = min(on, key=lambda s: s[2])[3]
            if col != last:
                times.append(sf + b - EARLY)
                cols.append(col)
                last = col
        if not cols:
            times, cols = [sf - EARLY], [WHITE]
        for o in objs:
            _fcurve_keys(o.data, 'color', np.asarray(cols), np.asarray(times, dtype=np.float64))
            o.data.color = cols[0]
            mesh = bpy.data.objects.get(o.get('mx_bar_mesh', '') or '')
            if mesh is not None and mesh.data.materials and mesh.data.materials[0].node_tree:
                mat = mesh.data.materials[0]
                if mat.node_tree.nodes.get('Emission') is not None:
                    _fcurve_keys(mat.node_tree, 'nodes["Emission"].inputs[0].default_value',
                                 np.asarray([tuple(c) + (1.0,) for c in cols]), np.asarray(times, dtype=np.float64))
                    act = mat.node_tree.animation_data.action
                    if act is not None and not act.name.startswith(RG.PREFIX):
                        act.name = mat.name + '_Audio'      # (named like the lights: the camera previews skip it)


def _key_pivots(scene, made, plans, spans, az, heading, sf):
    """The turning rigs' pivot to the camera's angle on every big hit and beat; L21's bars once a block."""
    piv = bpy.data.objects.get(RG.PIVOT)
    if piv is not None and any(r in made for r in LY.TURNING):
        fr = set()
        for u, (it, pl) in plans.items():
            f0, f1 = spans[u]
            fr |= {f for f, k in pl.hits if str(k).startswith('big')}
            fr.add(f0)
        fr |= set(_beat_frames(scene, spans))
        fr = sorted(f for f in fr if 0 <= f < len(az))
        times, vals, last = [], [], None
        for f in fr:
            v = heading + math.radians(float(az[f]))
            if last is None or abs(v - last) > 1e-4:
                times.append(sf + f - EARLY)
                vals.append(v)
                last = v
        if not vals:
            times, vals = [sf - EARLY], [heading]
        cols = np.zeros((len(vals), 3))
        cols[:, 2] = vals
        piv.rotation_mode = 'XYZ'
        _fcurve_keys(piv, 'rotation_euler', cols, np.asarray(times, dtype=np.float64))
    bp = bpy.data.objects.get(RG.BARS)
    if bp is not None and 'BARS' in made:
        starts = sorted(spans[u][0] for u, (it, pl) in plans.items() if 'BARS' in pl.levels)
        times = [sf + f - EARLY for f in starts] or [sf - EARLY]
        vals = [heading + math.radians(float(az[min(f, len(az) - 1)])) for f in starts] or [heading]
        cols = np.zeros((len(vals), 3))
        cols[:, 2] = vals
        bp.rotation_mode = 'XYZ'
        _fcurve_keys(bp, 'rotation_euler', cols, np.asarray(times, dtype=np.float64))


def _beat_frames(scene, spans):
    """The song's beats inside the light blocks, as frame indices."""
    from .. import transport
    fps = float(transport.fps(scene))
    bt, _d = SG.song_beats(scene)
    out = []
    for f0, f1 in spans.values():
        for t in bt:
            f = SG.frame_index(t, fps)
            if f0 <= f < f1:
                out.append(f)
    return out


# ====================================================================================== drivers
def _follow_channel(scene):
    """The channel Light Power follows, if the song has it (else 'NONE')."""
    lt = getattr(scene, 'mixxer_lights', None)
    ch = lt.follow if lt is not None else 'NONE'
    ac = bpy.data.objects.get('AUDIO_CTRL')
    return ch if ch != 'NONE' and ac is not None and ch in ac.keys() else 'NONE'


def _driver_on(idb, path, scene, lev_obj, e_obj, e_key, ch):
    """path on idb = lev x E x Light Power (x the followed channel): a simple expression, so nothing runs at render
    time (sectioncams._driver's, with the Lights track's own keys)."""
    try:
        idb.driver_remove(path)
    except Exception:
        pass
    fc = idb.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    vs = [('lev', 'OBJECT', lev_obj, '["mx_lev"]'), ('E', 'OBJECT', e_obj, '["%s"]' % e_key),
          ('g', 'SCENE', scene, '["mx_lights_power"]')]
    expr = 'lev*E*g'
    if ch != 'NONE':
        ac = bpy.data.objects['AUDIO_CTRL']
        vs += [('a', 'SCENE', scene, '["mx_lights_follow"]'), ('c', 'OBJECT', ac, '["%s"]' % ch)]
        if ch + '_gain' in ac.keys():
            vs.append(('cg', 'OBJECT', ac, '["%s_gain"]' % ch))
            expr = 'lev*E*g*(1.0-a+a*min(c*cg,1.5))'
        else:
            expr = 'lev*E*g*(1.0-a+a*min(c,1.5))'
    for nm, idt, ref, dp in vs:
        v = d.variables.new()
        v.name, v.type = nm, 'SINGLE_PROP'
        v.targets[0].id_type = idt
        v.targets[0].id = ref
        v.targets[0].data_path = dp
    d.expression = expr


def _drivers(scene, made):
    ch = _follow_channel(scene)
    for rig, objs in made.items():
        for o in objs:
            ld = o.data
            ok = ld.animation_data is not None and ld.animation_data.drivers.find('energy') is not None and \
                o.get('mx_follow', 'NONE') == ch
            if not ok:
                _driver_on(ld, 'energy', scene, o, o, 'mx_E', ch)
            mesh = bpy.data.objects.get(o.get('mx_bar_mesh', '') or '')
            if mesh is not None and mesh.data.materials and mesh.data.materials[0].node_tree:
                nt = mesh.data.materials[0].node_tree
                path = 'nodes["Emission"].inputs[1].default_value'
                if not ok or nt.animation_data is None or nt.animation_data.drivers.find(path) is None:
                    _driver_on(nt, path, scene, o, mesh, 'mx_Em', ch)
            o['mx_follow'] = ch
