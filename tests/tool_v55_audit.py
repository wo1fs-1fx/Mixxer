"""v55: an audit of every preset, the way its user meets it - what Preset Settings lets them change, whether each of
those controls changes the picture, whether the picture follows the song - and a test render of each.

Blender -b --factory-startup --python tool_v55_audit.py -- <src> <analysis_dir> <out_dir> [--keys K1,K2 | --part i/n]
    [--what census,knobs,react,frame] [--pct 13] [--samples 4] [--frame-pct 25] [--react-frames 96]

For each preset (defaults.ORDER, or --keys, or the i-th of n slices of it):
  census  Preset Settings drawn into a layout that writes down what it is given: the colours, the technique's knobs,
          the effects, the shape customizer (an FX Playlist preset: its colours, palettes and controls); and every
          input of its visualizers (the Visualizers panel's Shape & Motion), with the ones Preset Settings leaves out.
  knobs   a frame on a kick rendered small, then again with each control changed (a colour to its opposite, a number
          doubled or quartered, a switch flipped) and put back: the mean change of the picture. A control that
          changes nothing there is tried on a snare and in a drop before it is called dead. Twice unchanged first
          (the noise), and once more at the end (everything back).
  react   a few seconds rendered small, frame by frame: how its brightness and its change follow the kick, the
          snare and the song's energy.
  frame   a test render (JPEG).
Writes <out_dir>/audit_<tag>.json after every preset, and the frames into <out_dir>/frames. The analysis folder is
copied first; nothing of the user's is touched."""
import colorsys
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
OPT = {}
for i, a in enumerate(argv[3:]):
    if a.startswith('--'):
        OPT[a[2:]] = argv[3 + i + 1] if 3 + i + 1 < len(argv) and not argv[3 + i + 1].startswith('--') else '1'
WHAT = set(OPT.get('what', 'census,knobs,react,frame').split(','))
TAG = (OPT.get('part') or 'keys').replace('/', 'of')
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(os.path.join(OUT, 'frames'), exist_ok=True)
AD = os.path.join(OUT, 'cache_' + TAG)
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
RES_P = os.path.join(OUT, 'audit_%s.json' % TAG)
TMP = os.path.join(OUT, '_tmp_%s.png' % TAG)
res = {'items': {}, 'errors': [], 'window': {}}


def log(*a):
    print('MXAUDIT', *a, flush=True)


def save():
    tmp = RES_P + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(res, fh, indent=1, default=str)
    os.replace(tmp, RES_P)


# ------------------------------------------------------------------------------------ a layout that writes down
class Rec:
    """Stands in for a UILayout: keeps every property, button and label it is given (with the property's owner, so
    it can be changed), under the sections (layout panels) they are drawn in; and whether it was drawn greyed out
    (active or enabled off on its layout or one above it)."""
    SUB = ('row', 'column', 'box', 'split', 'grid_flow', 'column_flow')

    def __init__(self, out=None, path=(), off=False):
        object.__setattr__(self, 'out', out if out is not None else [])
        object.__setattr__(self, 'path', path)
        object.__setattr__(self, 'st', {'off': bool(off)})

    def __setattr__(self, k, v):
        if k in ('active', 'enabled') and not v:
            self.st['off'] = True
        elif k in ('active', 'enabled') and v:
            self.st['off'] = False

    def __getattr__(self, k):
        if k in Rec.SUB:
            return lambda *a, **kw: Rec(self.out, self.path, self.st['off'])
        if k in ('enabled', 'active'):
            return not self.st['off']
        if k.startswith(('scale', 'ui_units')):
            return 1.0
        return lambda *a, **kw: Rec(self.out, self.path, self.st['off'])

    def label(self, text='', **kw):
        self.out.append({'kind': 'label', 'text': str(text), 'path': self.path})

    def operator(self, idname, text=None, **kw):
        e = {'kind': 'op', 'id': idname, 'text': text, 'path': self.path, 'args': {}}
        self.out.append(e)

        class _O:
            def __setattr__(s, k, v):
                e['args'][k] = v
        return _O()

    def prop(self, data, prop, text=None, **kw):
        t = text
        if t is None:
            try:
                t = data.bl_rna.properties[prop].name or prop
            except Exception:
                t = prop
        elif t == '' and self.out and self.out[-1]['kind'] == 'label':
            t = self.out[-1]['text']            # (a swatch under its name)
        self.out.append({'kind': 'prop', 'data': data, 'prop': prop, 'text': t, 'path': self.path,
                         'grey': self.st['off']})

    def panel(self, idname, default_closed=False):
        return (Rec(self.out, self.path + ('hdr:' + idname,), self.st['off']),
                Rec(self.out, self.path + (idname,), self.st['off']))


def sections(out):
    """{section id: its title} from the headers' labels, and each entry's section: the titles of the sections it
    sits in, outermost first ('Shape & Motion / Rings')."""
    names = {}
    for e in out:
        if e['kind'] == 'label' and e['path'] and e['path'][-1].startswith('hdr:'):
            names.setdefault(e['path'][-1][4:], e['text'])
    for e in out:
        secs = [p for p in e['path'] if not p.startswith('hdr:')]
        e['section'] = ' / '.join(names.get(p, p) for p in secs)
    return names


# ------------------------------------------------------------------------------------ a control's value
def getv(e):
    d, p = e['data'], e['prop']
    v = d[p[2:-2]] if p.startswith('["') else getattr(d, p)
    if isinstance(v, (str, bool, int, float)):
        return v
    try:
        return tuple(float(x) for x in v)
    except (TypeError, ValueError):
        return v


def setv(e, v):
    d, p = e['data'], e['prop']
    if p.startswith('["'):
        cur = d[p[2:-2]]
        if isinstance(v, tuple):
            v = list(v) + ([float(x) for x in cur][len(v):] if hasattr(cur, '__len__') else [])
        d[p[2:-2]] = v
    else:
        cur = getattr(d, p)
        if hasattr(cur, '__len__') and not isinstance(cur, str) and len(cur) > len(v):
            v = tuple(v) + tuple(cur)[len(v):]
        setattr(d, p, v)
    idd = getattr(d, 'id_data', None)
    if idd is not None and hasattr(idd, 'update_tag'):
        try:
            idd.update_tag()
        except Exception:
            pass


def limits(e):
    """(low, high) of a control's slider where it has one, else (None, None)."""
    d, p = e['data'], e['prop']
    lo = hi = None
    try:
        if p.startswith('["'):
            ui = d.id_properties_ui(p[2:-2]).as_dict()
            lo, hi = ui.get('soft_min', ui.get('min')), ui.get('soft_max', ui.get('max'))
        else:
            r = d.bl_rna.properties[p]
            lo, hi = r.soft_min, r.soft_max
    except Exception:
        return None, None
    try:
        lo, hi = float(lo), float(hi)
    except (TypeError, ValueError):
        return None, None
    if not (-1e6 < lo < hi < 1e6):
        return None, None
    return lo, hi


def variants(v, lo=None, hi=None):
    """Other values to try for a control, the most telling first."""
    if isinstance(v, bool):
        return [not v]
    if isinstance(v, int):
        out = [v * 2 + 2, max(v // 3, 0), v + 1] if v >= 0 else [0, v * 2]
        if hi is not None:
            out = [int(min(x, hi)) for x in out]
        if lo is not None:
            out = [int(max(x, lo)) for x in out]
        return out
    if isinstance(v, float):
        if abs(v) < 1e-6:
            first = 0.5 * hi if hi is not None and hi > 2.0 else 1.0     # (a slider to 180: a quarter turn, not 1)
            out = [first, 0.35, 3.0]
        else:
            out = [v * 2.0, v * 0.25, v + 1.0, -v]
        if hi is not None and lo is not None:
            out = [min(hi, max(lo, x)) for x in out]
        return out
    if isinstance(v, tuple) and len(v) in (3, 4):
        h, s, val = colorsys.rgb_to_hsv(*[min(1.0, max(0.0, c)) for c in v[:3]])
        a = colorsys.hsv_to_rgb((h + 0.5) % 1.0, 1.0, max(val, 0.8))
        b = colorsys.hsv_to_rgb((h + 0.33) % 1.0, 1.0, 1.0)
        return [a, b, (1.0, 0.0, 1.0)]
    return []


def swing(v, lo, hi):
    """The deeper test's values: the ends of the control's slider (the far end first)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or lo is None or hi is None:
        return []
    ends = [hi, lo] if (v - lo) <= (hi - v) else [lo, hi]
    if isinstance(v, int):
        ends = [int(min(max(x, lo), max(v * 4 + 8, 16))) for x in ends]   # (a count: not to its thousands)
    return [x for x in ends if not same(x, v)]


def same(a, b):
    if isinstance(a, tuple) and isinstance(b, tuple):
        return max(abs(x - y) for x, y in zip(a, b)) < 1e-5
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-6 * max(1.0, abs(float(a)))
        except Exception:
            return False
    return a == b


def kind_of(v):
    if isinstance(v, bool):
        return 'switch'
    if isinstance(v, (int, float)):
        return 'number'
    if isinstance(v, tuple):
        return 'colour'
    if isinstance(v, str):
        return 'menu'
    return type(v).__name__


# ------------------------------------------------------------------------------------ rendering small
def setup_render(sc, pct, samples, jpeg=False):
    from mixxer import output
    r = sc.render
    output._set(r.image_settings, 'media_type', 'IMAGE')
    r.image_settings.file_format = 'JPEG' if jpeg else 'PNG'
    r.image_settings.color_mode = 'RGB'
    if jpeg:
        r.image_settings.quality = 88
    r.resolution_percentage = pct
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    if sc.render.engine == 'CYCLES':
        sc.cycles.samples = max(samples, 8)


def shot(sc, path=None):
    """Render the frame the scene is on; its pixels (h x w x 3, as saved)."""
    p = path or TMP
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p, check_existing=False)
    try:
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        w, h = im.size
    finally:
        bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[:, :, :3].copy()


def lum(a):
    return a @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def colourful(a):
    """How colourful a frame is, 0-1: the saturation of its lit pixels, the brighter weighing more (4D Julia's black
    and white 0.00, the memory smears 0.35-0.56). tool_v55_quiet.py asks it of a preset whose Hue turned nothing."""
    mx, mn = a.max(axis=-1), a.min(axis=-1)
    lit = mx > 0.12
    if int(lit.sum()) < 50:
        return 0.0
    return float((((mx - mn) / np.maximum(mx, 1e-6))[lit] * mx[lit]).sum() / mx[lit].sum())


def corr(a, b):
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-12 else 0.0


def best_lag(a, b, lags=range(-2, 4)):
    out = []
    for L in lags:
        if L >= 0:
            out.append(corr(a[L:], b[:len(b) - L]))
        else:
            out.append(corr(a[:L], b[-L:]))
    return max(out)


# ------------------------------------------------------------------------------------ the census
def census(sc):
    from mixxer import adjust
    from mixxer.viz import layers
    L = Rec()
    err = None
    trace = []
    try:
        adjust.collect(sc)
        if hasattr(adjust, 'TRACE'):            # (v55: the window says which control is which, and which are quiet)
            adjust.TRACE = trace
        adjust.draw(L, bpy.context)
    except Exception:
        err = traceback.format_exc()[-600:]
    finally:
        if hasattr(adjust, 'TRACE'):
            adjust.TRACE = None
    names = sections(L.out)
    props = [e for e in L.out if e['kind'] == 'prop']

    def ptr(d):
        try:
            return d.as_pointer()
        except Exception:
            return id(d)
    ids = {}
    for rid, d, pr, quiet, grey in trace:
        ids.setdefault((ptr(d), pr), []).append((rid, quiet))
    for e in props:                             # (in the order drawn; Shape & Motion's own rows have no id)
        hit = ids.get((ptr(e['data']), e['prop']))
        if hit and not e['section'].startswith('Shape & Motion'):
            e['id'], e['quiet'] = hit.pop(0) if len(hit) > 1 else hit[0]
    by = {}
    for e in props:
        by.setdefault(e['section'] or '(top)', []).append(e)
    lays = []
    drawn = set(str(e['text']) for e in props if e['text'])
    for o in layers.layer_objects():
        m = layers.viz_mod(o)
        if m is None or m.node_group is None:
            lays.append({'name': o.name, 'style': o.get('mx_style'), 'group': None})
            continue
        items = list(m.node_group.interface.items_tree)
        ins = []
        for it in items:
            if it.item_type != 'SOCKET' or it.in_out != 'INPUT' or it.socket_type in ('NodeSocketGeometry',
                                                                                      'NodeSocketMaterial'):
                continue
            pn = it.parent.name if it.parent is not None and it.parent.name else ''
            if pn.startswith('Data'):
                continue
            ins.append([pn, it.name, it.socket_type.replace('NodeSocket', '')])
        mats = []
        try:
            for mat in adjust._layer_mats(o):
                mats.append([mat.name, str(mat.get('mx_kind', ''))])
        except Exception:
            pass
        lays.append({'name': o.name, 'style': o.get('mx_style'), 'group': m.node_group.name, 'inputs': ins,
                     'reached': [n for _, n, _ in ins if n in drawn], 'mats': mats})
    adj = getattr(sc, 'mixxer_adj', None)
    out = {'ids': {k: [e.get('id') for e in v] for k, v in by.items()},
           'quiet': sorted(set(e['id'] for e in props if e.get('quiet'))),
           'quiet_out': sorted(set(e['id'] for e in props if e.get('quiet') and 'No effect in this preset'
                                   not in e['section'])),
           'picture': bool(getattr(adj, 'picture', False)),
           'quiet_list': sorted(adjust.quiet_ids(sc)) if hasattr(adjust, 'quiet_ids') else [],
           'sections': {k: [str(e['text'] or e['prop']) for e in v] for k, v in by.items()},
           'greyed': {k: [str(e['text'] or e['prop']) for e in v if e.get('grey')] for k, v in by.items()
                      if any(e.get('grey') for e in v)},
           'labels': [e['text'] for e in L.out if e['kind'] == 'label' and not (
               e['path'] and e['path'][-1].startswith('hdr:'))][:40],
           'ops': [(e['id'], e['text']) for e in L.out if e['kind'] == 'op'],
           'n_controls': len(props), 'section_names': names, 'layers': lays, 'error': err,
           'nothing': sum(1 for e in L.out if e['kind'] == 'label' and 'nothing to adjust' in e['text'])}
    return out, props


# ------------------------------------------------------------------------------------ the knobs
def knob_test(sc, props, frames, deep=(), budget=140):
    """Each control changed and put back: [{section, label, kind, grey, d, live, frame, tried, ...}] and what was
    measured about the test itself.
      test A  on a kick frame; what changed nothing there again on a snare and in a drop (two values, then three).
      test B  (deep) what is still dead and not drawn greyed out: to the ends of its slider and its other values, on
              the kick frame and on more frames through the song - live_b, with where and how (b).
    A control whose value will not go back as it was (stuck), one that moves other controls (moved), one that leaves
    the picture changed after it is put back (left) are written down, and the baseline is rendered again after them:
    no control is measured against a picture another one spoiled."""
    info = {'renders': 0}
    V0, rows = [], []
    for e in props:
        try:
            v0 = getv(e)
            V0.append(v0)
            lo, hi = limits(e)
            row = {'section': e['section'], 'label': str(e['text'] or e['prop']), 'kind': kind_of(v0), 'd': 0.0,
                   'live': False, 'tried': 0, 'grey': bool(e.get('grey'))}
            if e.get('id'):
                row['id'], row['quiet'] = e['id'], bool(e.get('quiet'))
            if isinstance(v0, (int, float)) and not isinstance(v0, bool) and lo is not None and (
                    v0 < lo - 1e-6 or v0 > hi + 1e-6):
                row['outside'] = [v0, lo, hi]          # (the preset's value is off its slider)
            if row['kind'] == 'menu':
                row['live'] = None
        except Exception as ex:
            V0.append(None)
            row = {'section': e['section'], 'label': str(e['text'] or e['prop']), 'kind': 'gone', 'd': 0.0,
                   'live': False, 'note': repr(ex)[:80], 'grey': bool(e.get('grey'))}
        rows.append(row)

    def render():
        info['renders'] += 1
        return shot(sc)

    def others_moved(i):
        """The controls (not i) whose value is no longer what it was: put back, and named."""
        out = []
        for j, e2 in enumerate(props):
            if j == i or rows[j]['kind'] in ('gone',):
                continue
            try:
                if not same(getv(e2), V0[j]):
                    out.append(rows[j]['label'])
                    setv(e2, V0[j])
            except Exception:
                pass
        return out

    def try_values(i, f, base, values, thr):
        """The control through these values on frame f against base: (the biggest change, the value that made it,
        the baseline - rendered again when the control spoiled it)."""
        e, row, v0 = props[i], rows[i], V0[i]
        best, at = 0.0, None
        for v1 in values:
            dirty = False
            try:
                setv(e, v1)
                if same(getv(e), v0):
                    continue
                row['tried'] += 1
                sc.frame_set(f)
                d = float(np.abs(render() - base).mean())
                if d > best:
                    best, at = d, v1
            except Exception as ex:
                row['note'] = repr(ex)[:80]
            finally:
                try:
                    setv(e, v0)
                    if not same(getv(e), v0):
                        row['stuck'] = repr(getv(e))[:60]
                        dirty = True
                except Exception as ex:
                    row['note'] = repr(ex)[:80]
                    dirty = True
                mv = others_moved(i)
                if mv:
                    row['moved'] = sorted(set(row.get('moved', []) + mv))[:8]
                    dirty = True
            if best > thr or dirty:                 # (it changed the picture: is the picture back?)
                sc.frame_set(f)
                again = render()
                left = float(np.abs(again - base).mean())
                if left > thr:
                    row['left'] = round(max(row.get('left', 0.0), left), 6)
                    base = again
            if best > thr:
                break
        return best, at, base

    todo = [i for i, r in enumerate(rows) if r['kind'] in ('number', 'switch', 'colour')]
    thr = 2.5e-4
    for fi, (fname, f) in enumerate(frames):
        if not todo:
            break
        sc.frame_set(f)
        base = render()
        if fi == 0:
            info['noise'] = round(float(np.abs(render() - base).mean()), 6)
            info['lum'] = round(float(lum(base).mean()), 4)
            thr = max(3.0 * info['noise'], 2.5e-4)
        still = []
        for i in todo:
            row = rows[i]
            if fi > 0 and row['section'].startswith('Shape & Motion'):
                continue                        # (every input of every visualizer: once, on the kick)
            lo, hi = limits(props[i])
            best, _at, base = try_values(i, f, base, variants(V0[i], lo, hi)[:2 if fi == 0 else 3], thr)
            if best > row['d']:
                row['d'], row['frame'] = round(best, 6), fname
            row['live'] = row['d'] > thr
            if not row['live']:
                still.append(i)
        sc.frame_set(f)
        if fi == 0:
            info['restored'] = round(float(np.abs(render() - base).mean()), 6)
        todo = still
    info['thr'] = round(thr, 6)
    # ---- test B: what is still dead, harder
    deep_rows = [i for i, r in enumerate(rows) if r.get('live') is False and not r['grey'] and
                 not r['section'].startswith('Shape & Motion')]
    if deep and deep_rows:
        spent = info['renders']
        for fname, f in [frames[0]] + list(deep):
            if not deep_rows or info['renders'] - spent > budget:
                break
            sc.frame_set(f)
            base = render()
            still = []
            for i in deep_rows:
                row = rows[i]
                lo, hi = limits(props[i])
                vals = swing(V0[i], lo, hi) + variants(V0[i], lo, hi)[:2]
                best, at, base = try_values(i, f, base, vals, thr)
                if best > thr:
                    row['live_b'] = True
                    row['b'] = {'d': round(best, 6), 'frame': fname, 'value': at if isinstance(at, (int, float, bool))
                                else [round(x, 3) for x in at]}
                else:
                    row.setdefault('live_b', False)
                    still.append(i)
            deep_rows = still
    return rows, info


# ------------------------------------------------------------------------------------ the song in the picture
def react_test(sc, f0, n, ch):
    Ls, Ds = [], []
    prev = None
    for k in range(n):
        sc.frame_set(f0 + k)
        a = shot(sc)
        Ls.append(float(lum(a).mean()))
        Ds.append(0.0 if prev is None else float(np.abs(a - prev).mean()))
        prev = a
    L, D = np.array(Ls), np.array(Ds)
    out = {'L_mean': round(float(L.mean()), 4), 'L_std': round(float(L.std()), 5), 'D_mean': round(float(D.mean()), 5),
           'D_max': round(float(D.max()), 5)}
    for nm in ('kick', 'snare', 'energy', 'bass', 'hats', 'beat_pulse'):
        if nm in ch:
            c = ch[nm]
            out['L~' + nm] = round(best_lag(L, c), 3)
            out['D~' + nm] = round(best_lag(D[1:], np.maximum(0.0, np.diff(c))), 3)
            out['D~' + nm + '_lvl'] = round(best_lag(D[1:], c[1:]), 3)
    out['best'] = round(max(v for k, v in out.items() if '~' in k), 3)
    out['best_of'] = max((k for k in out if '~' in k), key=lambda k: out[k])
    # (v2: and every other channel of the song, up to a third of a second late - a preset may follow the voice, the
    # bar, the build; one that spreads or decays answers late)
    allc = {}
    for nm, c in ch.items():
        if nm in ('section', 'bar', 'beat') or float(np.std(c)) < 1e-6:
            continue
        allc['L~' + nm] = best_lag(L, c, range(-2, 9))
        allc['D~' + nm] = best_lag(D[1:], np.maximum(0.0, np.diff(c)), range(-2, 9))
        allc['D~' + nm + '_lvl'] = best_lag(D[1:], c[1:], range(-2, 9))
    if allc:
        k_ = max(allc, key=lambda k: allc[k])
        out['best_all'], out['best_all_of'] = round(allc[k_], 3), k_
    return out


# ------------------------------------------------------------------------------------ run
try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds
    from mixxer.viz import groups
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
    z = np.load(os.path.join(AD, 'arrays.npz'))
    CH = {k[3:]: z[k].astype(np.float64) for k in z.files if k.startswith('ch_')}
    nfr = len(CH['kick'])
    a, b = int(8 * fps), min(int(30 * fps), nfr - 1)
    fk = a + int(np.argmax(CH['kick'][a:b] * (0.5 + CH.get('energy', CH['kick'])[a:b])))
    fs = a + int(np.argmax(CH['snare'][a:b])) if 'snare' in CH else fk
    drop = CH.get('drop')
    fd = int(np.argmax(drop[:min(nfr, int(120 * fps))])) if drop is not None and drop.max() > 0.2 else None
    NR = int(OPT.get('react-frames', 96))
    kv = np.array([CH['kick'][i:i + NR].std() for i in range(int(2 * fps), max(int(2 * fps) + 1, b - NR))])
    fr = int(2 * fps) + int(np.argmax(kv))
    FRAMES = [('kick', start + fk), ('snare', start + fs)] + ([('drop', start + fd)] if fd is not None else [])
    FPOST = start + int(round(20.0 * fps))
    # (the deeper test's frames: through the song, each on the loudest kick near its place)
    DEEP = []
    for share in (0.12, 0.38, 0.62, 0.86):
        c = int(share * (nfr - 1))
        w0, w1 = max(0, c - int(2 * fps)), min(nfr - 1, c + int(2 * fps))
        DEEP.append(('at %d%%' % round(share * 100), start + w0 + int(np.argmax(CH['kick'][w0:w1 + 1]))))
    res['window'] = {'song': info.get('name'), 'fps': fps, 'start': start, 'frames': FRAMES, 'react': [start + fr, NR],
                     'poster': FPOST, 'deep': DEEP, 'channels': sorted(CH)}
    log('song', info.get('name'), res['window'])
    order = list(defaults.ORDER)
    if OPT.get('keys'):
        keys = [k for k in OPT['keys'].split(',') if k in defaults.PRESETS]
    elif OPT.get('part'):
        i, n = [int(x) for x in OPT['part'].split('/')]
        keys = order[i - 1::n]
    else:
        keys = order
    PCT, SAMP = int(OPT.get('pct', 13)), int(OPT.get('samples', 4))
    t_all = time.time()
    for ki, key in enumerate(keys):
        t = time.time()
        item = res['items'].setdefault(key, {})
        try:
            defaults.apply(key, sc)
            p = defaults.PRESETS[key]
            item.update({'label': p[0], 'artist': p[1], 'kind': kinds.LABEL.get(kinds.preset_kind(key), ''),
                         'apply_s': round(time.time() - t, 2), 'engine': sc.render.engine,
                         'fxp': sc.get('mx_fxp', ''), 'look': sc.get('mx_look', '')})
            sim = key.startswith('FXP_SIM_') or sc.render.engine == 'CYCLES'
            props = []
            if 'census' in WHAT or 'knobs' in WHAT:
                item['census'], props = census(sc)
            if 'knobs' in WHAT and not sim:
                setup_render(sc, PCT, SAMP)
                t2 = time.time()
                rows, kinfo = knob_test(sc, props, FRAMES, DEEP if OPT.get('deep', '1') != '0' else ())
                item['knobs'], item['knob_info'] = rows, kinfo
                item['knobs_s'] = round(time.time() - t2, 1)
                if sc.get('mx_fxp'):                # (an FX Playlist preset: do its sets of colours repaint it?)
                    from mixxer.viz import fxplaylist
                    if fxplaylist.has_palette(sc):
                        sc.frame_set(FRAMES[0][1])
                        b0 = shot(sc)
                        dd = {}
                        for nm in ('Solar', 'Ice'):
                            fxplaylist.set_palette(sc, nm)
                            sc.frame_set(FRAMES[0][1])
                            dd[nm] = round(float(np.abs(shot(sc) - b0).mean()), 6)
                        fxplaylist.set_palette(sc, '')
                        sc.frame_set(FRAMES[0][1])
                        dd['back'] = round(float(np.abs(shot(sc) - b0).mean()), 6)
                        item['palette'] = dd
            if 'react' in WHAT and not sim:
                setup_render(sc, PCT, SAMP)
                t2 = time.time()
                item['react'] = react_test(sc, start + fr, NR, {k: v[fr:fr + NR] for k, v in CH.items()})
                item['react_s'] = round(time.time() - t2, 1)
            if 'frame' in WHAT:
                fpost = FPOST
                if OPT.get('poster-search') and not sim:
                    # (a preset that starts its drawing again on the bar may be caught with nothing drawn yet: of
                    # this frame and eight more through the next two bars, the brightest that is not a flash)
                    setup_render(sc, PCT, SAMP)
                    bpm = float((info.get('beats') or {}).get('bpm', 120.0) or 120.0)
                    bar = 4.0 * 60.0 / max(bpm, 30.0) * fps
                    cand = []
                    for q in range(9):
                        f = FPOST + int(round(q * bar / 4.0))
                        sc.frame_set(f)
                        cand.append((float(lum(shot(sc)).mean()), f))
                    ok_ = [c for c in cand if c[0] < 0.6] or cand
                    fpost = max(ok_)[1]
                    item['frame_search'] = [[round(a_, 4), f] for a_, f in cand]
                setup_render(sc, int(OPT.get('frame-pct', 25)), 8 if sim else 16, jpeg=True)
                sc.frame_set(fpost)
                t2 = time.time()
                fp = os.path.join(OUT, 'frames', key + '.jpg')
                a_ = shot(sc, fp)
                item['frame'] = key + '.jpg'
                item['frame_at'] = fpost
                item['frame_s'] = round(time.time() - t2, 2)
                item['frame_lum'] = round(float(lum(a_).mean()), 4)
                item['frame_clip'] = round(float((lum(a_) > 0.97).mean()), 4)
                item['frame_sat'] = round(colourful(a_), 4)
            kn = item.get('knobs', [])
            view = [r for r in kn if not r.get('grey') and not r.get('quiet') and
                    not r['section'].startswith('Shape & Motion')]
            dead = [r['label'] for r in view if r.get('live') is False]
            deadb = [r['label'] for r in view if r.get('live') is False and r.get('live_b') is False]
            odd = [r['label'] for r in kn if r.get('stuck') or r.get('moved') or r.get('left') or r.get('outside')]
            wrong = [r['label'] for r in kn if (r.get('grey') or r.get('quiet')) and r.get('live')]
            rc = item.get('react') or {}
            log('%d/%d' % (ki + 1, len(keys)), key, '%.1f s' % (time.time() - t), 'controls',
                (item.get('census') or {}).get('n_controls'), 'in view', len(view), 'grey',
                sum(1 for r in kn if r.get('grey')), 'quiet', sum(1 for r in kn if r.get('quiet')), 'dead', len(dead),
                dead[:5], 'dead deep', len(deadb), deadb[:5], 'odd', odd[:4], 'grey or quiet but live', wrong[:4],
                'react', rc.get('best'), rc.get('best_of'))
        except Exception:
            item['error'] = traceback.format_exc()
            res['errors'].append(key + ': ' + item['error'][-300:])
            log('ERROR', key, item['error'])
        save()
    res['secs'] = round(time.time() - t_all, 1)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
log('DONE %d items, %d errors' % (len(res.get('items', {})), len(res.get('errors', []))))
