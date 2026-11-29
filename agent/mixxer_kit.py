"""mixxer_kit: a toolbox for an agent working inside a running Mixxer.

Mixxer is Blender with one big add-on (`mixxer`). An agent reaches it through Blender's MCP server, whose
`execute_blender_code` tool runs Python inside the app. This file gives that Python short, tested calls for what a
person does in Mixxer's panels, so the agent does not have to find its way through the add-on first. Everything it
does goes through the same functions and operators as the buttons: nothing here runs at render time, nothing is
keyed or driven that Mixxer would not key or drive itself, and every change is one step of Undo (Cmd-Z).

Load it once in a session (the path is this file's folder), then call it:

    import sys, importlib
    sys.path.insert(0, '/Users/<you>/Desktop/Mixxer/agent')         # wherever this file is
    import mixxer_kit as mk; importlib.reload(mk)
    result = mk.status()

Every call returns plain data (dicts, lists, numbers, strings): assign it to `result` and the MCP tool sends it back.
`mk.help()` lists the calls.

    where am I            status()  songs()  moments()
    a song                open_song(path)  open_song_folder(folder)  song_sources()  relink_song(...)
    whole scenes          presets(search)  preset(key)  put_on(key)  looks()  put_look(key)  environments()
                          put_environment(key)  accents()  set_accent(key)
                          my_looks()  save_look(name)  put_my_look(name)
    what the person sees  controls(section)  set_control(ref, value)  masters(hue, saturation, glow)  reset_colours()
    one visualizer        visualizers()  inputs(viz)  set_input(viz, name, value)  its surface: material(viz)
                          set_material(viz, knob, value)
    the music in it       channels()  reactions(viz)  react(viz, target, channel, amount)  unreact(viz, id)
    camera and picture    camera()  set_camera(...)  grade()  set_grade(...)
    time                  goto(seconds / frame / bar / section)  play()  stop()
    looking               shot(path, percent)  (and the MCP server's own screenshot tools)
    out                   render_settings(...)  render_frame(path)  save_project(path)
    a long render         long_render(...)  long_render_status()  stop_long_render()

Written for Mixxer v56 (28 November 2026) on Blender 5.2. Tested by agent/tests/kit_test.py (in a background
Mixxer) and through the MCP server in the app itself (agent/tests/mcp_e2e.py)."""
import json
import os
import signal
import subprocess
import sys
import time

import bpy

__version__ = '1.2 (Mixxer v56)'
_REF = {}                 # the last controls() listing, by ref (set_control looks the control up again by it)


# ------------------------------------------------------------------------------------------------ small things
def _sc():
    return bpy.context.scene


def _mods():
    """Mixxer's modules (ImportError when this is not Mixxer, or its add-on is not registered)."""
    import mixxer  # noqa: F401
    from mixxer import adjust, bake, defaults
    from mixxer.viz import envs, layers, materials, modulate
    from mixxer.viz import scene as stage
    return {'adjust': adjust, 'bake': bake, 'defaults': defaults, 'envs': envs, 'layers': layers,
            'materials': materials, 'modulate': modulate, 'stage': stage}


def _override():
    """A window and its 3D view for operators that want one (code sent through MCP runs from a timer, with no
    area of its own). {} in a background Mixxer."""
    wm = bpy.context.window_manager
    for win in (wm.windows if wm is not None else ()):
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                for region in area.regions:
                    if region.type == 'WINDOW':
                        return {'window': win, 'area': area, 'region': region, 'screen': win.screen}
    for win in (wm.windows if wm is not None else ()):
        return {'window': win, 'screen': win.screen}
    return {}


def _op(op, *args, **kw):
    """Run an operator in the 3D view's context. -> its result as a list ('FINISHED' ...)."""
    ov = _override()
    if ov:
        with bpy.context.temp_override(**ov):
            return sorted(op(*args, **kw))
    return sorted(op(*args, **kw))


def undo_push(message):
    """One step of Undo for what was just changed by hand (operators make their own). Quietly nothing in a
    background Mixxer."""
    if bpy.app.background:
        return False
    try:
        ov = _override()
        if ov:
            with bpy.context.temp_override(**ov):
                bpy.ops.ed.undo_push(message='Claude: ' + message)
        else:
            bpy.ops.ed.undo_push(message='Claude: ' + message)
        return True
    except Exception:
        return False


def _hex(c):
    """A linear colour as the '#rrggbb' a person would read."""
    def enc(x):
        x = min(1.0, max(0.0, float(x)))
        x = 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1.0 / 2.4)) - 0.055
        return int(round(255.0 * x))
    return '#%02x%02x%02x' % (enc(c[0]), enc(c[1]), enc(c[2]))


def _lin(v):
    """'#rrggbb' (as seen on screen) -> linear (r, g, b); a tuple is taken as linear already."""
    if isinstance(v, str):
        s = v.lstrip('#')
        if len(s) != 6:
            raise ValueError('a colour is "#rrggbb" or (r, g, b) linear: %r' % (v,))

        def dec(h):
            x = int(h, 16) / 255.0
            return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
        return (dec(s[0:2]), dec(s[2:4]), dec(s[4:6]))
    return tuple(float(x) for x in v)


def _viz(name):
    """A visualizer by its name ('MX_Lattice Tunnel' or 'Lattice Tunnel'), or by its number in visualizers()."""
    objs = _mods()['layers'].layer_objects()
    if isinstance(name, int):
        if 0 <= name < len(objs):
            return objs[name]
        raise KeyError('there are %d visualizers (0 to %d)' % (len(objs), len(objs) - 1))
    for o in objs:
        if o.name == name or o.name[3:] == name:
            return o
    low = str(name).lower()
    hit = [o for o in objs if low in o.name.lower()]
    if len(hit) == 1:
        return hit[0]
    raise KeyError('no visualizer %r here: %s' % (name, [o.name for o in objs]))


def help():
    """The calls of this kit, each with its first line."""
    out = {}
    for k, v in sorted(globals().items()):
        if callable(v) and not k.startswith('_') and getattr(v, '__module__', None) == __name__ and v.__doc__:
            out[k] = ' '.join(v.__doc__.strip().split('\n\n')[0].split())
    return out


# ------------------------------------------------------------------------------------------------ where am I
def status():
    """Where things stand: the app, the file, the song, what is on (preset, Look, set, accent, visualizers), the
    frame, the render settings, and whether Mixxer is busy (an import or a bake runs in the background: wait for
    busy to be False, asking again in a later call - never in a loop inside one call, the jobs are polled by the
    same thread)."""
    m = _mods()
    sc = _sc()
    st = getattr(sc, 'mixxer', None)
    info = m['bake'].song(sc)
    out = {'kit': __version__,
           'app': {'binary': bpy.app.binary_path, 'blender': bpy.app.version_string,
                   'background': bpy.app.background, 'settings': bpy.utils.user_resource('CONFIG'),
                   'mixxer_source': os.path.dirname(os.path.dirname(m['bake'].__file__))},
           'file': {'path': bpy.data.filepath, 'unsaved_changes': bool(bpy.data.is_dirty)},
           'song': None, 'busy': bool(getattr(st, 'busy', False)), 'message': getattr(st, 'status', ''),
           'error': getattr(st, 'error', '')}
    try:
        from mixxer import ui
        out['app']['build'] = ui.build_label()
    except Exception:
        pass
    if info:
        fps = float(info.get('fps', sc.render.fps))
        out['song'] = {'name': info.get('name'), 'folder': sc.get('mixxer_dir', ''),
                       'seconds': round(float(info.get('duration', 0.0)), 2), 'frames': int(info.get('n_frames', 0)),
                       'fps': fps, 'bpm': round(float((info.get('beats') or {}).get('bpm') or 0.0), 2),
                       'key': (info.get('key') or {}).get('name'), 'sections': len(info.get('sections') or []),
                       'stems': (info.get('separation') or {}).get('label')}
    key = sc.get('mx_preset', '')
    P = m['defaults'].PRESETS
    out['preset'] = {'key': key, 'label': P[key][0], 'artist': P[key][1]} if key in P else None
    out['look'] = sc.get('mx_look', '')
    out['environment'] = sc.get('mx_env', '')
    out['accent'] = sc.get('mx_palette', '')
    out['fx_playlist'] = bool(sc.get('mx_fxp'))
    out['visualizers'] = visualizers()
    fps = sc.render.fps / max(sc.render.fps_base, 1e-6)
    out['frame'] = {'now': sc.frame_current, 'start': sc.frame_start, 'end': sc.frame_end,
                    'seconds': round((sc.frame_current - sc.frame_start) / fps, 3)}
    scr = getattr(bpy.context, 'screen', None) or (_override().get('screen'))
    out['playing'] = bool(getattr(scr, 'is_animation_playing', False))
    out['render'] = render_settings()
    return out


def songs(root=None):
    """The analysed songs on this Mac (folders of ~/Music/Mixxer, or of `root`), newest first, with whether their
    audio is where the analysis says it is."""
    root = os.path.expanduser(root or '~/Music/Mixxer')
    out = []
    if not os.path.isdir(root):
        return out
    for d in os.listdir(root):
        p = os.path.join(root, d, 'analysis.json')
        if not os.path.isfile(p):
            continue
        try:
            a = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            out.append({'folder': os.path.join(root, d), 'error': repr(e)})
            continue
        src = [s for s in a.get('sources', []) if s.get('path')]
        out.append({'folder': os.path.join(root, d), 'name': a.get('name'),
                    'seconds': round(float(a.get('duration', 0.0)), 1),
                    'bpm': round(float((a.get('beats') or {}).get('bpm') or 0.0), 1),
                    'audio_found': sum(1 for s in src if os.path.exists(s['path'])), 'audio_files': len(src),
                    'changed': time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(p)))})
    out.sort(key=lambda r: r.get('changed', ''), reverse=True)
    return out


def moments():
    """Frames worth looking at: the song's sections (with the drops), the first drop, a bar line in every section,
    and the frame the scene is on."""
    m = _mods()
    sc = _sc()
    info = m['bake'].song(sc)
    if not info:
        return {'song': None}
    fps = float(info.get('fps', 24))
    start = sc.frame_start

    def fr(t):
        return start + int(round(float(t) * fps))
    secs = []
    for s in info.get('sections') or []:
        secs.append({'label': s.get('label'), 'from': fr(s.get('start', 0.0)), 'to': fr(s.get('end', 0.0)),
                     'seconds': round(float(s.get('start', 0.0)), 2), 'drop': bool(s.get('drop_start')),
                     'bars': [s.get('bar_start'), s.get('bar_end')]})
    drops = [s for s in secs if s['drop']]
    try:                                                 # (the bar the playhead is in: half a frame's leeway,
        from mixxer import transport                     # a bar line falls between two frames)
        bars = int(transport.bar_position(sc, float(info.get('duration', 0.0)))) + 1
        bar_now = int(transport.bar_position(sc, (sc.frame_current - start + 0.5) / fps)) + 1
    except Exception:
        bars = bar_now = None
    return {'now': sc.frame_current, 'bar_now': bar_now, 'first_frame': start, 'last_frame': sc.frame_end,
            'fps': fps, 'first_drop': (drops[0]['from'] + int(0.5 * fps)) if drops else None,
            'sections': secs, 'bars': bars}


# ------------------------------------------------------------------------------------------------ a song
def open_song(path):
    """Import a song (one audio file, the full mix) as dragging it onto Mixxer does: it is split into stems and
    analysed in the background. Returns at once: ask status() again until busy is False (a song takes from a few
    seconds to a couple of minutes)."""
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    r = _op(bpy.ops.mixxer.import_song, 'EXEC_DEFAULT', filepath=path)
    st = _sc().mixxer
    return {'started': r, 'busy': bool(st.busy), 'message': st.status}


def song_sources(folder=None):
    """The audio files a song's analysis points at (its mix and stems), and whether each is there. `folder`: a
    song folder; default: the song that is open."""
    folder = os.path.expanduser(folder or _sc().get('mixxer_dir', '') or '')
    p = os.path.join(folder, 'analysis.json')
    if not os.path.isfile(p):
        raise FileNotFoundError('no analysis.json in %r' % folder)
    a = json.load(open(p, encoding='utf-8'))
    return {'folder': folder, 'name': a.get('name'),
            'sources': [{'role': s.get('role'), 'path': s.get('path'), 'there': bool(s.get('path')) and
                         os.path.exists(s['path'])} for s in a.get('sources', [])]}


def relink_song(folder, search=(), write=False):
    """A song folder copied from another Mac points at audio where it was there. This finds each missing file -
    a stem inside the folder itself, the mix by its name in the folders of `search` (and ~/Downloads, ~/Music,
    the folder's parent) - and, with write=True, writes the new places into its analysis.json (the old file kept
    beside it as analysis.json.before_relink, once). Without write it only says what it would do."""
    folder = os.path.abspath(os.path.expanduser(folder))
    p = os.path.join(folder, 'analysis.json')
    a = json.load(open(p, encoding='utf-8'))
    where = [os.path.expanduser(x) for x in search] + [os.path.expanduser('~/Downloads'),
                                                         os.path.expanduser('~/Music'), os.path.dirname(folder)]
    base = os.path.basename(folder)
    changes, missing = [], []
    for s in a.get('sources', []):
        old = s.get('path')
        if not old or os.path.exists(old):
            continue
        new = None
        if ('/' + base + '/') in old:                               # a stem that lives in the song's own folder
            cand = os.path.join(folder, old.split('/' + base + '/', 1)[1])
            new = cand if os.path.exists(cand) else None
        if new is None:
            for d in where:
                cand = os.path.join(d, os.path.basename(old))
                if os.path.exists(cand):
                    new = cand
                    break
        if new is None:
            missing.append({'role': s.get('role'), 'path': old})
        else:
            changes.append({'role': s.get('role'), 'from': old, 'to': new})
            s['path'] = new
    if write and changes:
        keep = p + '.before_relink'
        if not os.path.exists(keep):
            with open(keep, 'w', encoding='utf-8') as f:
                f.write(open(p, encoding='utf-8').read())
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(a, f)
        os.replace(tmp, p)
    return {'folder': folder, 'changed': changes, 'still_missing': missing, 'written': bool(write and changes)}


def open_song_folder(folder):
    """Open a song that is already analysed, straight from its folder (one of songs()): the steps Mixxer takes
    when an import finishes - the channels baked, the stage and a Look built if there is none, the sound strips,
    the frame on the first drop, the output preset. For a folder copied from another Mac see relink_song first:
    audio that is not found is left out (the picture is all there, the scene is silent)."""
    m = _mods()
    from mixxer import ops
    sc = _sc()
    folder = os.path.abspath(os.path.expanduser(folder))
    if not os.path.isfile(os.path.join(folder, 'analysis.json')):
        raise FileNotFoundError('no analysis.json in %r' % folder)
    if getattr(sc.mixxer, 'busy', False):
        return {'opened': False, 'why': 'Mixxer is busy: %s' % sc.mixxer.status}
    src = song_sources(folder)['sources']
    ov = _override()
    if ov:
        with bpy.context.temp_override(**ov):
            ops._after_analysis(sc, {'meta': {'dir': folder}}, {})
    else:
        ops._after_analysis(sc, {'meta': {'dir': folder}}, {})
    mix = [s['path'] for s in src if s['role'] == 'MIX' and s['there']]
    if mix:                                              # (what an import of the mix would have noted)
        sc['mixxer_inputs'] = json.dumps(mix)
    undo_push('open ' + os.path.basename(folder))
    info = m['bake'].song(sc) or {}
    return {'opened': True, 'song': info.get('name'), 'frames': [sc.frame_start, sc.frame_end],
            'audio_missing': [s for s in src if s['path'] and not s['there']], 'message': sc.mixxer.status}


# ------------------------------------------------------------------------------------------------ whole scenes
def presets(search='', artist=None, limit=60):
    """Mixxer's presets (498 ready-made scenes): key, label, artist and what each is. `search`: words that must
    all be in the label, the artist or the description; `artist`: one of the gallery's sections."""
    D = _mods()['defaults']
    words = [w for w in str(search).lower().split() if w]
    out = []
    for k in D.ORDER:
        label, art, _icon, desc, spec = D.PRESETS[k]
        if artist and art.lower() != str(artist).lower():
            continue
        hay = ' '.join((k, label, art, desc)).lower()
        if all(w in hay for w in words):
            out.append({'key': k, 'label': label, 'artist': art, 'what': desc})
    return {'found': len(out), 'of': len(D.ORDER), 'presets': out[:limit],
            'artists': [a for a, _ks in D.GROUPS]}


def preset(key):
    """One preset as it is written down: its Look, set, rig, accent, effects, camera and grade (plain data - the
    recipe put_on follows)."""
    D = _mods()['defaults']
    k = _preset_key(key)
    label, art, _icon, desc, spec = D.PRESETS[k]
    return {'key': k, 'label': label, 'artist': art, 'what': desc, 'recipe': json.loads(json.dumps(spec, default=str))}


def _preset_key(key):
    D = _mods()['defaults']
    if key in D.PRESETS:
        return key
    low = str(key).strip().lower()
    hit = [k for k in D.ORDER if D.PRESETS[k][0].lower() == low]
    if not hit:
        hit = [k for k in D.ORDER if low in D.PRESETS[k][0].lower() or low == k.lower()]
    if len(hit) == 1:
        return hit[0]
    if not hit:
        raise KeyError('no preset %r: try presets(%r)' % (key, key))
    raise KeyError('%r fits %d presets: %s' % (key, len(hit), [(k, D.PRESETS[k][0]) for k in hit[:12]]))


def put_on(key):
    """Put a preset on the song (its key, or its label as the gallery shows it): the Presets button. One step of
    Undo. A simulation's first use bakes in the background: status() says when it is done."""
    m = _mods()
    sc = _sc()
    if not m['bake'].song(sc):
        return {'put_on': False, 'why': 'no song is open: open_song(path) or open_song_folder(folder) first'}
    k = _preset_key(key)
    r = _op(bpy.ops.mixxer.apply_preset, key=k)
    return {'put_on': 'FINISHED' in r, 'key': k, 'label': m['defaults'].PRESETS[k][0],
            'visualizers': [o.name for o in m['layers'].layer_objects()], 'busy': bool(sc.mixxer.busy),
            'message': sc.mixxer.status}


def _catalogue(d):
    out = []
    for k, v in d.items():
        v = v if isinstance(v, (tuple, list)) else (v,)
        strs = [x for x in v if isinstance(x, str)]
        out.append({'key': k, 'label': strs[0] if strs else k, 'what': strs[1] if len(strs) > 1 else ''})
    return out


def looks():
    """The Looks: the visualizers alone (a set and the rest stay as they are)."""
    return _catalogue(_mods()['layers'].LOOKS)


def put_look(key):
    """Replace the visualizers with a Look (the Looks button). One step of Undo."""
    L = _mods()['layers']
    if key not in L.LOOKS:
        low = str(key).lower()
        hit = [c['key'] for c in looks() if c['label'].lower() == low]
        if len(hit) != 1:
            raise KeyError('no Look %r: see looks()' % (key,))
        key = hit[0]
    r = _op(bpy.ops.mixxer.apply_look, look=key)
    return {'put_on': 'FINISHED' in r, 'look': key, 'visualizers': [o.name for o in L.layer_objects()]}


def environments():
    """The sets (Environment): what stands around the visualizers. VOID is none, TRANSPARENT renders on alpha."""
    return _catalogue(_mods()['envs'].ENVS)


def put_environment(key):
    """Build a set around the visualizers (the Environment button). One step of Undo."""
    E = _mods()['envs']
    if key not in E.ENVS:
        raise KeyError('no set %r: see environments()' % (key,))
    r = _op(bpy.ops.mixxer.apply_env, env=key)
    return {'put_on': 'FINISHED' in r, 'environment': _sc().get('mx_env', '')}


def accents():
    """The accents (palettes): the one colour scheme the visualizers, lights and set are tinted with."""
    M = _mods()['materials']
    out = []
    for k, v in M.PALETTES.items():
        strs = [x for x in v if isinstance(x, str)]
        out.append({'key': k, 'label': strs[-1] if strs else k, 'colour': strs[0] if strs else ''})
    return {'now': _sc().get('mx_palette', ''), 'accents': out}


def set_accent(key):
    """Tint everything with an accent (the Accent swatches). One step of Undo."""
    M = _mods()['materials']
    if key not in M.PALETTES:
        raise KeyError('no accent %r: %s' % (key, sorted(M.PALETTES)))
    r = _op(bpy.ops.mixxer.palette, name=key)
    return {'set': 'FINISHED' in r, 'accent': _sc().get('mx_palette', '')}


def my_looks():
    """The person's saved Looks (My Looks: ~/Music/Mixxer/Presets)."""
    d = os.path.expanduser('~/Music/Mixxer/Presets')
    return sorted(os.path.splitext(f)[0] for f in os.listdir(d) if f.endswith('.json')) if os.path.isdir(d) else []


def save_look(name, overwrite=False):
    """Save what is on now (visualizers, sliders, reactions, colours, set, light, grade, camera) as one of My
    Looks. It refuses a name that is taken unless overwrite=True: ask the person before replacing one."""
    safe = name.replace(' ', '_')
    taken = [n for n in my_looks() if n.lower() in (name.lower(), safe.lower())]
    if taken and not overwrite:
        return {'saved': False, 'why': 'there is a Look called %r already: another name, or overwrite=True' % taken[0]}
    r = _op(bpy.ops.mixxer.preset_save, 'EXEC_DEFAULT', name=name, overwrite=bool(overwrite))
    return {'saved': 'FINISHED' in r, 'my_looks': my_looks()}


def put_my_look(name):
    """Put one of My Looks on the song. One step of Undo."""
    r = _op(bpy.ops.mixxer.preset_apply, name=name)
    return {'put_on': 'FINISHED' in r, 'visualizers': [o.name for o in _mods()['layers'].layer_objects()]}


# ------------------------------------------------------------------------------------------------ what the person sees
class _Rec:
    """Stands in for the panel's layout: writes down every control the Preset Settings window draws (with the
    property's owner, so it can be read and set), the sections they are drawn under, and whether greyed out."""
    def __init__(self, out=None, path=(), off=False):
        object.__setattr__(self, 'out', out if out is not None else [])
        object.__setattr__(self, 'path', path)
        object.__setattr__(self, 'st', {'off': bool(off)})

    def __setattr__(self, k, v):
        if k in ('active', 'enabled'):
            self.st['off'] = not v

    def __getattr__(self, k):
        if k in ('enabled', 'active'):
            return not self.st['off']
        if k.startswith(('scale', 'ui_units')):
            return 1.0
        return lambda *a, **kw: _Rec(self.out, self.path, self.st['off'])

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
            t = self.out[-1]['text']                    # (a swatch under its name)
        self.out.append({'kind': 'prop', 'data': data, 'prop': prop, 'text': str(t), 'path': self.path,
                         'grey': self.st['off']})

    def panel(self, idname, default_closed=False):
        return (_Rec(self.out, self.path + ('hdr:' + idname,), self.st['off']),
                _Rec(self.out, self.path + (idname,), self.st['off']))


def _getv(e):
    d, p = e['data'], e['prop']
    v = d[p[2:-2]] if p.startswith('["') else getattr(d, p)
    if isinstance(v, (str, bool, int, float)):
        return v
    try:
        return tuple(float(x) for x in v)
    except (TypeError, ValueError):
        return str(v)


def _limits(e):
    d, p = e['data'], e['prop']
    try:
        if p.startswith('["'):
            ui = d.id_properties_ui(p[2:-2]).as_dict()
            lo, hi = ui.get('soft_min', ui.get('min')), ui.get('soft_max', ui.get('max'))
        else:
            r = d.bl_rna.properties[p]
            lo, hi = r.soft_min, r.soft_max
        lo, hi = float(lo), float(hi)
    except Exception:
        return None
    return [lo, hi] if -1e6 < lo < hi < 1e6 else None


def _draw_settings():
    m = _mods()
    L = _Rec()
    m['adjust'].draw(L, bpy.context)
    names = {}
    for e in L.out:
        if e['kind'] == 'label' and e['path'] and e['path'][-1].startswith('hdr:'):
            names.setdefault(e['path'][-1][4:], e['text'])
    props = []
    seen = {}
    for e in L.out:
        if e['kind'] != 'prop':
            continue
        secs = [p for p in e['path'] if not p.startswith('hdr:')]
        e['section'] = ' / '.join(names.get(p, p) for p in secs) or 'Preset Settings'
        ref = '%s / %s' % (e['section'], e['text'])
        seen[ref] = seen.get(ref, 0) + 1
        e['ref'] = ref if seen[ref] == 1 else '%s #%d' % (ref, seen[ref])
        props.append(e)
    notes = [e['text'] for e in L.out if e['kind'] == 'label' and not (e['path'] and e['path'][-1].startswith('hdr:'))]
    return props, notes


def controls(section=None, quiet=False, limit=400):
    """The controls of Preset Settings, as the person has them in the window under the gallery: every colour,
    slider, switch and menu of what is on, by section ('Colour', 'Effects', 'Stage & Lens', 'Shape & Motion / ...').
    Each has a `ref` to give set_control, its value (a colour as '#rrggbb' and linear), its slider's range, and
    `greyed` (it counts for nothing as the others are set). `section`: only those whose section holds this text.
    The ones Mixxer folds away as 'No effect in this preset' are left out unless quiet=True."""
    props, notes = _draw_settings()
    _REF.clear()
    out = []
    for e in props:
        _REF[e['ref']] = e
        is_quiet = 'No effect in this preset' in e['section']
        if is_quiet and not quiet:
            continue
        if section and str(section).lower() not in e['section'].lower():
            continue
        v = _getv(e)
        row = {'ref': e['ref'], 'section': e['section'], 'label': e['text']}
        if isinstance(v, bool):
            row.update(kind='switch', value=v)
        elif isinstance(v, (int, float)):
            row.update(kind='number', value=round(v, 5) if isinstance(v, float) else v)
            lim = _limits(e)
            if lim:
                row['range'] = lim
        elif isinstance(v, tuple) and len(v) in (3, 4):
            row.update(kind='colour', value=_hex(v), linear=[round(x, 5) for x in v[:3]])
        elif isinstance(v, str):
            row.update(kind='menu', value=v)
            try:
                items = [i.identifier for i in e['data'].bl_rna.properties[e['prop']].enum_items]
                if items:
                    row['choices'] = items
            except Exception:
                pass
        else:
            row.update(kind=type(v).__name__, value=str(v))
        if e.get('grey'):
            row['greyed'] = True
        if is_quiet:
            row['no_effect_here'] = True
        out.append(row)
    sections = []
    for e in props:
        if e['section'] not in sections:
            sections.append(e['section'])
    return {'count': len(out), 'sections': sections, 'notes': notes[:12], 'controls': out[:limit]}


def set_control(ref, value):
    """Set one control of Preset Settings by its ref from controls() ('Colour / Accent', 'Effects / Speed #2' ...).
    A colour is '#rrggbb' as seen on screen, or (r, g, b) linear; a number is kept inside what can be typed;
    a switch is True / False. One step of Undo. -> the value it has now."""
    props, _notes = _draw_settings()
    by = {e['ref']: e for e in props}
    e = by.get(ref)
    if e is None:
        low = str(ref).lower()
        hit = [r for r in by if r.lower() == low] or [r for r in by if r.lower().endswith('/ ' + low)]
        if len(hit) != 1:
            raise KeyError('no control %r now (%d alike): call controls() again' % (ref, len(hit)))
        e = by[hit[0]]
    d, p = e['data'], e['prop']
    old = _getv(e)
    if isinstance(old, tuple) and len(old) in (3, 4):
        v = _lin(value)
        v = tuple(v[:3]) + tuple(old[3:])
    elif isinstance(old, bool):
        v = bool(value)
    elif isinstance(old, int):
        v = int(round(float(value)))
    elif isinstance(old, float):
        v = float(value)
    else:
        v = value
    if p.startswith('["'):
        d[p[2:-2]] = list(v) if isinstance(v, tuple) else v
    else:
        setattr(d, p, v)
    idd = getattr(d, 'id_data', None)
    if idd is not None and hasattr(idd, 'update_tag'):
        idd.update_tag()
    undo_push('%s = %s' % (e['text'], value))
    new = _getv(e)
    return {'ref': e['ref'], 'was': _hex(old) if isinstance(old, tuple) else old,
            'now': _hex(new) if isinstance(new, tuple) else new}


def masters(hue=None, saturation=None, glow=None):
    """The three masters at the top of Preset Settings: Hue (every colour turned round the wheel together, in
    degrees, -180 to 180), Saturation (0 to 2) and Glow (0 to 4); 0 / 1 / 1 is as the preset was made. Where no
    colour of the preset is a knob they turn the whole picture instead (turns_the_whole_picture). A colour set by
    hand is where the next turn starts from. No argument: what they are now."""
    sc = _sc()
    adj = getattr(sc, 'mixxer_adj', None)
    if adj is None:
        return None
    changed = False
    for k, v in (('hue', hue), ('sat', saturation), ('glow', glow)):
        if v is not None:
            setattr(adj, k, float(v))
            changed = True
    if changed:
        undo_push('colour masters')
    return {'hue': round(adj.hue, 4), 'saturation': round(adj.sat, 4), 'glow': round(adj.glow, 4),
            'turns_the_whole_picture': bool(getattr(adj, 'picture', False)), 'colours': len(adj.items)}


def reset_colours():
    """Reset Colours: the masters back to 0 / 1 / 1, so every colour they turned is as the preset made it again.
    A colour set by hand (a swatch, set_control) stays as it was set: Mixxer takes it as that colour's new base.
    For the preset's own colours all round, put the preset on again."""
    return _op(bpy.ops.mixxer.adjust_reset)


# ------------------------------------------------------------------------------------------------ one visualizer
def visualizers():
    """The visualizers that are on (the Look's layers): name, kind, its node group, where it stands, its surface's
    material and what is stacked on it."""
    m = _mods()
    L = m['layers']
    out = []
    for i, o in enumerate(L.layer_objects()):
        mod = L.viz_mod(o)
        mat = None
        try:
            mat = L.get_input(mod, 'Material') if mod is not None else None
        except Exception:
            pass
        out.append({'n': i, 'name': o.name, 'kind': o.get('mx_style'),
                    'nodes': mod.node_group.name if mod is not None and mod.node_group else None,
                    'location': [round(x, 3) for x in o.location], 'scale': round(o.scale[0], 3),
                    'material': mat.name if mat is not None else None,
                    'stacked': [x.name for x in o.modifiers if x is not mod],
                    'hidden': bool(o.hide_viewport or o.hide_render)})
    return out


def inputs(viz):
    """Every input of a visualizer (what Shape & Motion shows), by the panel it sits in: name, type, value, range.
    The song's own inputs (the data it reads) are left out."""
    m = _mods()
    L = m['layers']
    o = _viz(viz)
    mod = L.viz_mod(o)
    if mod is None or mod.node_group is None:
        return {'visualizer': o.name, 'inputs': []}
    out = []
    for it in mod.node_group.interface.items_tree:
        if it.item_type != 'SOCKET' or it.in_out != 'INPUT':
            continue
        if it.socket_type in ('NodeSocketGeometry',) or it.name in m['modulate'].DATA_INPUTS:
            continue
        pn = it.parent.name if it.parent is not None and it.parent.name else ''
        if pn.startswith('Data'):
            continue
        try:
            v = getattr(mod.properties.inputs, it.identifier).value
        except Exception:
            continue
        row = {'panel': pn, 'name': it.name, 'type': it.socket_type.replace('NodeSocket', '')}
        if hasattr(v, 'name') and not isinstance(v, str):
            row['value'] = v.name                        # (a material, an object, a collection)
        elif isinstance(v, (bool, int, float, str)):
            row['value'] = round(v, 5) if isinstance(v, float) else v
        else:
            try:
                row['value'] = [round(float(x), 5) for x in v]
            except Exception:
                row['value'] = str(v)
        for a, b in (('min_value', 'min'), ('max_value', 'max')):
            if hasattr(it, a):
                try:
                    x = float(getattr(it, a))
                    if abs(x) < 1e30:
                        row[b] = x
                except Exception:
                    pass
        try:
            row['counts_now'] = bool(mod.is_input_used(it.identifier))
        except Exception:
            pass
        out.append(row)
    return {'visualizer': o.name, 'nodes': mod.node_group.name, 'inputs': out}


def set_input(viz, name, value):
    """Set one input of a visualizer by its name (as inputs() gives it). One step of Undo. -> its value now."""
    L = _mods()['layers']
    o = _viz(viz)
    mod = L.viz_mod(o)
    old = L.get_input(mod, name)
    if isinstance(old, bool):
        value = bool(value)
    elif isinstance(old, int):
        value = int(round(float(value)))
    elif isinstance(old, float):
        value = float(value)
    L.set_input(mod, name, value)
    undo_push('%s: %s = %s' % (o.name[3:], name, value))
    new = L.get_input(mod, name)
    return {'visualizer': o.name, 'input': name, 'was': old if isinstance(old, (bool, int, float, str)) else str(old),
            'now': new if isinstance(new, (bool, int, float, str)) else str(new)}


def material(viz):
    """The knobs of a visualizer's surface (its material's 'MX ...' values and colours): glow, base glow, gamma,
    roughness, the accent and the other colours it is drawn with."""
    L = _mods()['layers']
    o = _viz(viz)
    mat = L.get_input(L.viz_mod(o), 'Material')
    out = {}
    if mat is None or mat.node_tree is None:
        return {'visualizer': o.name, 'material': None, 'knobs': out}
    for n in mat.node_tree.nodes:
        if not n.name.startswith('MX ') or not n.outputs:
            continue
        s = n.outputs[0]
        try:
            v = s.default_value
            out[n.name] = round(float(v), 5) if isinstance(v, (int, float)) else _hex(v)
        except Exception:
            pass
    return {'visualizer': o.name, 'material': mat.name, 'knobs': out}


def set_material(viz, knob, value):
    """Set a knob of a visualizer's surface ('MX Glow', 'MX Accent' ...): a number, or a colour as '#rrggbb'.
    One step of Undo."""
    m = _mods()
    L = m['layers']
    o = _viz(viz)
    mat = L.get_input(L.viz_mod(o), 'Material')
    k = m['materials'].knob(mat, knob) if mat is not None else None
    if k is None:
        raise KeyError('%s has no knob %r: %s' % (o.name, knob, sorted(material(viz)['knobs'])))
    cur = k.default_value
    if isinstance(cur, (int, float)):
        k.default_value = float(value)
    else:
        v = _lin(value)
        k.default_value = tuple(v[:3]) + (1.0,)
    undo_push('%s: %s' % (o.name[3:], knob))
    return material(viz)['knobs'].get(knob)


# ------------------------------------------------------------------------------------------------ the music in it
def channels():
    """The song's channels a slider can follow (the StemSync channels on AUDIO_CTRL): kick, snare, hats, bass ..."""
    return list(_mods()['modulate'].channel_items())


def reactions(viz=None):
    """Audio Reactions: which sliders follow which channel (value = base + amount x the channel). `viz`: one
    visualizer; default: all of them. Also what could follow one (targets)."""
    m = _mods()
    M = m['modulate']
    objs = [_viz(viz)] if viz is not None else m['layers'].layer_objects()
    out = []
    for o in objs:
        links = []
        for r in M.mods(o):
            links.append({'id': r['id'], 'target': r['target'], 'label': M.label(r['target']), 'channel': r['ch'],
                          'base': o.get('mxm_%s_b' % r['id']), 'amount': o.get('mxm_%s_a' % r['id'])})
        row = {'visualizer': o.name, 'reactions': links}
        if viz is not None:
            row['targets'] = [k for k, _l in M.target_items(o)]
        out.append(row)
    return out


def react(viz, target, channel, amount=None):
    """Make a slider of a visualizer follow a channel of the song: target is 'input:<its name>', 'mat:MX Glow',
    'obj:scale' ... (reactions(viz)['targets']), channel one of channels(). amount: how far the channel moves it
    (default: Mixxer's own guess for that slider). One link per target: a new one replaces the old. One step of
    Undo."""
    m = _mods()
    o = _viz(viz)
    if channel not in channels():
        raise KeyError('no channel %r: %s' % (channel, channels()))
    rec = m['modulate'].add(o, target, channel, amount)
    undo_push('%s follows %s' % (target, channel))
    return {'visualizer': o.name, 'id': rec['id'], 'target': target, 'channel': channel,
            'base': o.get('mxm_%s_b' % rec['id']), 'amount': o.get('mxm_%s_a' % rec['id'])}


def set_reaction(viz, id, base=None, amount=None, channel=None):
    """Change a reaction: where the slider rests (base), how far the channel moves it (amount), which channel."""
    m = _mods()
    o = _viz(viz)
    if id not in [r['id'] for r in m['modulate'].mods(o)]:
        raise KeyError('%s has no reaction %r' % (o.name, id))
    if base is not None:
        o['mxm_%s_b' % id] = float(base)
    if amount is not None:
        o['mxm_%s_a' % id] = float(amount)
    if channel is not None:
        m['modulate'].set_channel(o, id, channel)
    o.update_tag()
    undo_push('reaction ' + id)
    return [r for r in reactions(viz)[0]['reactions'] if r['id'] == id][0]


def unreact(viz, id):
    """Stop a slider following the song (it keeps its base value). One step of Undo."""
    m = _mods()
    o = _viz(viz)
    m['modulate'].remove(o, id)
    undo_push('reaction off')
    return reactions(viz)[0]['reactions']


# ------------------------------------------------------------------------------------------------ camera and picture
def camera():
    """The house camera's knobs (MX_CamCtrl): mode (0 orbit, 1 still front, 2 drift, 3 tunnel, 4 orbit with the
    song), radius, height, lens, punch on the kick, shake on the snare ... with what each is and its range. A
    preset that frames itself (FX Playlist) has its own camera instead."""
    m = _mods()
    cc = bpy.data.objects.get('MX_CamCtrl')
    if cc is None:
        return None
    out = {}
    for k, d, lo, hi, desc in m['stage'].CAM_KNOBS:
        if k in cc.keys():
            v = cc[k]
            out[k] = {'value': round(float(v), 4), 'range': [lo, hi], 'what': desc}
    cam = bpy.data.objects.get('CAM_Mixxer')
    return {'knobs': out, 'active_camera': _sc().camera.name if _sc().camera else None,
            'depth_of_field': bool(cam.data.dof.use_dof) if cam is not None else None}


def set_camera(**knobs):
    """Set knobs of the house camera: set_camera(radius=14, height=2, lens=24, mode=1). One step of Undo."""
    m = _mods()
    cc = bpy.data.objects.get('MX_CamCtrl')
    if cc is None:
        raise RuntimeError('no house camera here (no stage yet, or the preset frames itself)')
    known = {k: (lo, hi) for k, _d, lo, hi, _desc in m['stage'].CAM_KNOBS}
    hard = getattr(m['stage'], 'CAM_HARD', {})
    for k, v in knobs.items():
        if k not in known or k not in cc.keys():
            raise KeyError('no camera knob %r: %s' % (k, sorted(known)))
        lo, hi = hard.get(k, known[k])
        cc[k] = type(cc[k])(min(hi, max(lo, float(v))))
    cc.update_tag()
    st = getattr(_sc(), 'mixxer', None)
    if st is not None and 'mode' in knobs:
        try:
            st['cam_mode'] = int(cc['mode'])
        except Exception:
            pass
    undo_push('camera')
    return {k: round(float(cc[k]), 4) for k in knobs}


_GRADE = ('exposure', 'look', 'bloom', 'threshold', 'saturation', 'vignette', 'grain', 'dispersion')


def grade():
    """The grade (Post): exposure, the view's look, bloom and the brightness it starts from (threshold),
    saturation, vignette, grain, dispersion - the ones this scene has."""
    return _mods()['envs']._post_get(list(_GRADE))


def set_grade(**values):
    """Set parts of the grade: set_grade(bloom=0.4, threshold=1.2, exposure=-0.3, grain=0.1). One step of Undo."""
    E = _mods()['envs']
    bad = [k for k in values if k not in _GRADE]
    if bad:
        raise KeyError('not part of the grade: %s (it has %s)' % (bad, list(_GRADE)))
    E._post_set(values)
    undo_push('grade')
    return E._post_get(list(values))


# ------------------------------------------------------------------------------------------------ time
def goto(seconds=None, frame=None, bar=None, section=None):
    """Move the playhead: to a time in the song, a frame, a bar (1 = the first), or a section's start by its
    number in moments() or its label ('Drop')."""
    m = _mods()
    sc = _sc()
    info = m['bake'].song(sc) or {}
    fps = float(info.get('fps', sc.render.fps))
    f = None
    if frame is not None:
        f = int(frame)
    elif seconds is not None:
        f = sc.frame_start + int(round(float(seconds) * fps))
    elif bar is not None:
        from mixxer import transport
        last = int(transport.bar_position(sc, float(info.get('duration', 0.0)))) + 1
        if not 1 <= float(bar) <= last:
            raise KeyError('the song has bars 1 to %d' % last)
        f = sc.frame_start + int(round(transport.time_at_bar(sc, float(bar) - 1.0) * fps))
    elif section is not None:
        secs = moments().get('sections') or []
        hit = [s for i, s in enumerate(secs) if i == section or str(s['label']).lower() == str(section).lower()]
        if not hit:
            raise KeyError('no section %r: %s' % (section, [s['label'] for s in secs]))
        f = hit[0]['from']
    if f is None:
        raise ValueError('give seconds, frame, bar or section')
    f = min(sc.frame_end, max(sc.frame_start, f))
    sc.frame_set(f)
    return {'frame': f, 'seconds': round((f - sc.frame_start) / fps, 3)}


def play(from_start=False):
    """Play (or pause) the song in the view, as the Mixxer panel's button does."""
    return _op(bpy.ops.mixxer.play, from_start=bool(from_start))


def stop():
    """Stop playing."""
    scr = _override().get('screen')
    if scr is not None and scr.is_animation_playing:
        return _op(bpy.ops.screen.animation_cancel, restore_frame=False)
    return ['NOT_PLAYING']


# ------------------------------------------------------------------------------------------------ looking, out
def _out_state(sc):
    r = sc.render
    im = r.image_settings
    st = {'filepath': r.filepath, 'percent': r.resolution_percentage, 'file_format': im.file_format,
          'color_mode': im.color_mode}
    for k in ('media_type', 'quality', 'compression'):
        if hasattr(im, k):
            st[k] = getattr(im, k)
    return st


def _out_restore(sc, st):
    r = sc.render
    im = r.image_settings
    if 'media_type' in st:
        try:
            im.media_type = st['media_type']
        except Exception:
            pass
    for k in ('file_format', 'color_mode', 'quality', 'compression'):
        if k in st:
            try:
                setattr(im, k, st[k])
            except Exception:
                pass
    r.filepath = st['filepath']
    r.resolution_percentage = st['percent']


def shot(path=None, percent=50, frame=None):
    """Render the frame the scene is on (or `frame`) as a small PNG, with the scene's own engine, grade and
    Visual FX, and put every output setting back as it was. -> where the picture is. It blocks Mixxer while it
    renders (a second or a few). For a look at the window as it is, the MCP server's own screenshot tools are
    quicker: get_screenshot_of_window_as_image, get_screenshot_of_area_as_image."""
    sc = _sc()
    if frame is not None:
        sc.frame_set(int(frame))
    if path is None:
        d = os.path.join(bpy.app.tempdir, 'mixxer_kit')
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, 'shot_%05d.png' % sc.frame_current)
    path = os.path.abspath(os.path.expanduser(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    keep = _out_state(sc)
    t = time.time()
    try:
        im = sc.render.image_settings
        if hasattr(im, 'media_type'):
            im.media_type = 'IMAGE'
        im.file_format = 'PNG'
        im.color_mode = 'RGB'
        sc.render.resolution_percentage = int(percent)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
    finally:
        _out_restore(sc, keep)
    ok = os.path.isfile(path)
    return {'picture': path if ok else None, 'frame': sc.frame_current, 'seconds': round(time.time() - t, 2),
            'size': [int(sc.render.resolution_x * percent / 100), int(sc.render.resolution_y * percent / 100)],
            'output_settings_back': _out_state(sc) == keep}


def render_settings(width=None, height=None, percent=None, start=None, end=None, folder=None, samples=None):
    """Blender's own render settings for the song (Mixxer presets them once: MP4 with the song, 1920 x 1080, into
    ~/Movies/Mixxer/<song>/). No argument: what they are. With arguments: the size, the frames to render, the
    folder, the samples. The format is left alone (change it in Blender's Output properties)."""
    sc = _sc()
    r = sc.render
    changed = False
    if width is not None:
        r.resolution_x, changed = int(width), True
    if height is not None:
        r.resolution_y, changed = int(height), True
    if percent is not None:
        r.resolution_percentage, changed = int(percent), True
    if start is not None:
        sc.frame_start, changed = int(start), True
    if end is not None:
        sc.frame_end, changed = int(end), True
    if folder is not None:
        folder = os.path.abspath(os.path.expanduser(folder))
        r.filepath, changed = os.path.join(folder, os.path.basename(r.filepath) or 'mixxer_'), True
    if samples is not None:
        if r.engine == 'CYCLES':
            sc.cycles.samples = int(samples)
        else:
            sc.eevee.taa_render_samples = int(samples)
        changed = True
    if changed:
        undo_push('render settings')
    im = r.image_settings
    fmt = im.file_format
    if fmt == 'FFMPEG':
        fmt = '%s / %s%s' % (r.ffmpeg.format, r.ffmpeg.codec, ' + %s audio' % r.ffmpeg.audio_codec
                             if r.ffmpeg.audio_codec != 'NONE' else '')
    out = {'engine': r.engine, 'size': [r.resolution_x, r.resolution_y], 'percent': r.resolution_percentage,
           'fps': round(r.fps / max(r.fps_base, 1e-6), 3), 'frames': [sc.frame_start, sc.frame_end],
           'output': bpy.path.abspath(r.filepath), 'format': fmt, 'transparent': bool(r.film_transparent)}
    try:
        out['samples'] = sc.cycles.samples if r.engine == 'CYCLES' else sc.eevee.taa_render_samples
    except Exception:
        pass
    return out


def render_frame(path, frame=None, percent=None):
    """The frame at full size (or `percent`) as a PNG at `path`: what F12 gives, saved. Output settings are put
    back. It blocks Mixxer while it renders."""
    sc = _sc()
    return shot(path, percent if percent is not None else sc.render.resolution_percentage, frame)


def save_project(path=None):
    """Save the scene as a .blend (the project: the song baked in, what is on, the cameras, the render settings).
    No path: save where it is; a file never saved before needs a path. Does not replace another file: ask the
    person first, then pass the same path with their say-so by saving through Blender (File > Save As)."""
    if path is None:
        if not bpy.data.filepath:
            return {'saved': False, 'why': 'this file has no place yet: give a path'}
        bpy.ops.wm.save_mainfile()
        return {'saved': True, 'path': bpy.data.filepath}
    path = os.path.abspath(os.path.expanduser(path))
    if not path.endswith('.blend'):
        path += '.blend'
    if os.path.exists(path) and os.path.normpath(path) != os.path.normpath(bpy.data.filepath):
        return {'saved': False, 'why': '%s is there already: another name' % path}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return {'saved': True, 'path': bpy.data.filepath}


# ------------------------------------------------------------------------------------------------ a long render
def _long(out=None, name=None):
    """Where a long render of this project lives: -> (project, app, tool, out, name) with the defaults filled in."""
    blend = bpy.data.filepath
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render_song.py')
    b = bpy.app.binary_path or ''
    app = b.split('/Contents/MacOS/')[0] if '/Contents/MacOS/' in b else None
    name = name or (os.path.splitext(os.path.basename(blend))[0] if blend else 'mixxer')
    if out:
        out = os.path.abspath(os.path.expanduser(out))
    else:
        out = os.path.dirname(bpy.path.abspath(_sc().render.filepath)) or os.path.dirname(blend)
        try:
            os.makedirs(out, exist_ok=True)
        except OSError:
            out = os.path.join(os.path.expanduser('~/Movies/Mixxer'), name)
    return blend, app, tool, out, name


def long_render(out=None, name=None, start=None, end=None, percent=None, size=None, samples=None, chunk=240,
                min_free_gb=None, delete_frames=False, dry_run=False):
    """Render the SAVED project to a video in the background, the safe way for a long one: in chunks, each by a
    fresh Mixxer with no window, picked up where it stopped if anything goes wrong (agent/render_song.py; its top
    says all it does). It renders the file as it is on disk: save_project() first, and again after a change.
    Returns at once: long_render_status() says how far it is, stop_long_render() stops it; it goes on when this
    Mixxer is closed. The frames (PNGs) and the video go to `out` (default: the project's output folder,
    ~/Movies/Mixxer/<song>/) under `name` (default: the project's name). start / end: frames; percent or
    size='1920x1080': the size; chunk: frames per process; min_free_gb: it stops rather than leave less than
    this free on the disk of `out` (10 if not given: full-size frames are big, a song is 10 to 20 GB of them).
    dry_run=True: only say what it would do."""
    blend, app, tool, out, name = _long(out, name)
    if not blend:
        return {'started': False, 'why': 'the project is not saved yet: save_project(path) first'}
    if app is None or not os.path.isfile(tool):
        return {'started': False, 'why': 'needs Mixxer.app and agent/render_song.py (%r, %r)' % (app, tool)}
    cmd = [sys.executable, '-B', tool, blend, '--app', app, '--out', out, '--name', name, '--chunk',
           str(int(chunk))]               # (-B: this Python is the app's own; it writes nothing into the app)
    for flag, v in (('--start', start), ('--end', end), ('--percent', percent), ('--size', size),
                    ('--samples', samples), ('--min-free-gb', min_free_gb)):
        if v is not None:
            cmd += [flag, str(v)]
    if delete_frames:
        cmd.append('--delete-frames')
    env = {k: v for k, v in os.environ.items() if k != 'OCIO' and not k.startswith(('BLENDER_USER_', 'PYTHON'))}
    note = 'the project has changes that are not saved: the render is of the file as it was last saved' \
        if bpy.data.is_dirty else ''
    if dry_run:
        r = subprocess.run(cmd + ['--dry-run'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                           universal_newlines=True, timeout=600)
        return {'started': False, 'dry_run': True, 'exit': r.returncode, 'note': note,
                'said': [ln for ln in r.stdout.splitlines() if ln.startswith('RENDER')]}
    st = long_render_status(out, name)
    if st.get('running'):
        return {'started': False, 'why': 'a long render of this project is running already', 'status': st}
    os.makedirs(out, exist_ok=True)
    console = os.path.join(out, name + '_render_console.log')
    with open(console, 'a', encoding='utf-8') as lf:
        lf.write('\n$ %s\n' % ' '.join(cmd))
        lf.flush()
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env,
                             start_new_session=True)
    return {'started': True, 'pid': p.pid, 'out': out, 'name': name, 'console': console, 'note': note,
            'ask': 'long_render_status() for how far it is'}


def long_render_status(out=None, name=None):
    """How far the long render of this project is: running or not, frames there, the last lines it said, the video
    when it is done."""
    _blend, _app, _tool, out, name = _long(out, name)
    res = {'out': out, 'name': name, 'running': False, 'frames_there': 0, 'said': [], 'video': None}
    try:
        with open(os.path.join(out, name + '_render.lock'), encoding='utf-8') as f:
            pid = int(f.read().strip() or 0)
        os.kill(pid, 0)
        res.update(running=True, pid=pid)
    except (OSError, ValueError):
        pass
    fdir = os.path.join(out, name + '_frames')
    if os.path.isdir(fdir):
        res['frames_there'] = len([f for f in os.listdir(fdir) if f.endswith('.png')])
    try:
        with open(os.path.join(out, name + '_render.json'), encoding='utf-8') as f:
            stt = json.load(f)
        res['frames_wanted'] = int(stt['end']) - int(stt['start']) + 1
        last = (stt.get('runs') or [{}])[-1]
        res['last_run'] = {k: last.get(k) for k in ('began', 'ended', 'encoded', 'stopped') if k in last}
        if last.get('encoded') and os.path.isfile(stt.get('video', '')):
            res['video'] = stt['video']
    except (OSError, ValueError, KeyError):
        pass
    try:
        with open(os.path.join(out, name + '_render_console.log'), encoding='utf-8') as f:
            res['said'] = [ln.strip() for ln in f.read().splitlines() if ln.startswith('RENDER')][-4:]
    except OSError:
        pass
    return res


def stop_long_render(out=None, name=None):
    """Stop the long render of this project. What is rendered stays: long_render() again carries on from there."""
    st = long_render_status(out, name)
    if not st.get('running'):
        return {'stopped': False, 'why': 'no long render of this project is running', 'status': st}
    pid = st['pid']
    try:
        os.kill(pid, signal.SIGINT)                 # (it stops its background Mixxer and says so)
        for _i in range(100):
            time.sleep(0.25)
            os.kill(pid, 0)
        os.killpg(os.getpgid(pid), signal.SIGTERM)  # (still there after 25 s: the whole group)
    except OSError:
        pass
    return {'stopped': True, 'status': long_render_status(out, name)}

