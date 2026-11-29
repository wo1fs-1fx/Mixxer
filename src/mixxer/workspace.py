"""The Studio workspace: Mixxer's 'Logic inside Blender' screen, laid out like Logic's main window.

    +--------------------------------------------------------------------------------+
    | Control bar: 3D / ?  |<< < > [] >  |  LCD: bar beat  tempo  4/4  key  |  S click A      |
    +------------+------------------------------------------------+------------------+
    | Inspector  | Tracks: headers (M / S / volume), arrangement, | Monitor (camera) |
    | (Properties| chords, tempo, ruler, regions, hits, cameras  +------------------+
    |  music tab:+------------------------------------------------+ Shots (library: |
    |  the track,| Mixer: EQ, Visual FX, sends, React, faders,    |  moving previews |
    |  detection,| meters, M / S, Visuals aux, Stereo Out          |  to drag onto    |
    |  tempo ...)|                                                |  the cameras)    |
    +------------+------------------------------------------------+------------------+

The startup file carries it as the 'Studio' tab next to 'Mixxer'. Blender switches workspaces between event-loop
iterations and only sizes new areas when the screen redraws, so building it (build/make_startup.py) runs in steps
on a timer. A file made before the Studio existed gets it appended from the Mixxer template's startup.blend; a Studio
from before the Shots view had the column to itself loses the Scope under it once (drop_scope), the Shots view taking
its room (the Scope is still a click away in the view's header).
"""
import os

import bpy

STUDIO = 'Studio'
MAIN = 'Mixxer'


# ------------------------------------------------------------------------------------ layout
def _split(win, area, direction, factor):
    """Split an area of the window's current screen; returns (top, bottom) or (left, right).

    Blender keeps the original area on the larger side and puts the new one on the side the factor points to
    (factor > 0.5: top / right; otherwise bottom / left). Area positions refresh only on the next redraw, so the
    sides come from that rule, not from area.x / area.y."""
    scr = win.screen
    before = {a.as_pointer() for a in scr.areas}
    with bpy.context.temp_override(window=win, screen=scr, area=area):
        bpy.ops.screen.area_split(direction=direction, factor=factor)
    new = [a for a in scr.areas if a.as_pointer() not in before]
    if not new:
        raise RuntimeError('could not split the %s area' % area.type)
    n = new[0]
    if direction == 'HORIZONTAL':
        return (n, area) if factor > 0.5 else (area, n)
    return (area, n) if factor > 0.5 else (n, area)


def scope_area(area, name, mode, header=True):
    from . import audioview
    area.type = 'NODE_EDITOR'
    area.ui_type = audioview.TREE
    sp = area.spaces.active
    sp.node_tree = audioview.ensure_tree(name, mode)
    sp.show_region_toolbar = False
    sp.show_region_ui = False
    sp.show_region_header = header
    try:
        sp.overlay.show_context_path = False
    except Exception:
        pass
    return sp


def monitor_area(area):
    area.type = 'VIEW_3D'
    sp = area.spaces.active
    sp.shading.type = 'RENDERED'
    sp.region_3d.view_perspective = 'CAMERA'
    sp.lock_camera = False
    sp.show_region_ui = False
    sp.show_region_toolbar = False
    sp.show_gizmo = False
    sp.overlay.show_overlays = False
    for attr in ('show_region_header', 'show_region_tool_header', 'show_region_asset_shelf'):
        try:
            setattr(sp, attr, False)
        except Exception:
            pass
    return sp


def properties_area(area, context='SCENE'):
    area.type = 'PROPERTIES'
    sp = area.spaces.active
    try:
        sp.show_properties_scene = True
        sp.context = context
    except Exception:
        pass
    return sp


def _close_all_but(win, keep_ptr, log=print):
    """Close one area other than keep (the smallest first). -> True when only keep is left (or nothing closes)."""
    scr = win.screen
    others = sorted((a for a in scr.areas if a.as_pointer() != keep_ptr), key=lambda a: a.width * a.height)
    if not others:
        return True
    for a in others:
        try:
            with bpy.context.temp_override(window=win, screen=scr, area=a):
                bpy.ops.screen.area_close()
            return False
        except Exception as e:
            log('Studio: could not close %s (%s)' % (a.type, e))
    return True     # nothing more closes: lay out what is there


def layout_studio(win, log=print):
    """Lay the window's current screen out as the Studio. Call it while the Studio workspace is showing (Blender only
    builds an editor in an area that is on screen).

    Returns `step()`, to call on later event-loop iterations until it returns True: closing areas and splitting new
    ones only take effect at the next redraw (an area made by a split has no size until then, and Blender won't
    split an area without one)."""
    st = {'phase': 'close', 'tries': 0}
    main = max(win.screen.areas, key=lambda a: a.width * a.height)
    st['main'] = main.as_pointer()

    def get(ptr):
        return next((a for a in win.screen.areas if a.as_pointer() == ptr), None)

    def step():
        st['tries'] += 1
        ph = st['phase']
        if ph == 'close':
            if st['tries'] > 40 or _close_all_but(win, st['main'], log):
                st['phase'] = 'wait_main'
            return False
        if ph == 'wait_main':
            main = get(st['main'])
            if main is None:            # the kept area went away in a join: use the biggest one
                main = max(win.screen.areas, key=lambda a: a.width * a.height)
                st['main'] = main.as_pointer()
            if main.width < 64 or main.height < 64:
                return False
            ui = bpy.context.preferences.system.ui_scale or 1.0
            W, H = float(main.width), float(main.height)
            cb_h = min(0.12 * H, max(52.0 * ui, 0.055 * H))
            insp_w = min(0.24 * W, max(300.0 * ui, 0.19 * W))
            right_w = min(0.30 * W, max(320.0 * ui, 0.23 * W))
            others = [a for a in win.screen.areas if a.as_pointer() != st['main']]
            # every split cuts the original area (it keeps the larger piece and its old size, so it splits again)
            cb, rest = _split(win, main, 'HORIZONTAL', 1.0 - cb_h / H)
            insp, rest = _split(win, rest, 'VERTICAL', insp_w / W)
            center, right = _split(win, rest, 'VERTICAL', (W - insp_w - right_w) / (W - insp_w))
            tracks, mixer = _split(win, center, 'HORIZONTAL', 0.54)    # the mixer gets the bigger half
            scope_area(cb, 'Scope Control', 'CONTROL', header=False)
            properties_area(insp)
            scope_area(tracks, 'Scope Tracks', 'TRACKS')
            scope_area(mixer, 'Scope Mixer', 'MIXER')
            monitor_area(right)
            for a in others:       # whatever would not close becomes something useful
                if a.type not in ('PROPERTIES',):
                    scope_area(a, 'Scope Overview', 'OVERVIEW')
            st['right'] = right.as_pointer()
            st['phase'] = 'right'
            return False
        if ph == 'right':
            right = get(st.get('right'))
            if right is None:
                return True
            if right.width < 8 or right.height < 8:
                return False
            # the monitor on top at the camera's 16:9, the Shots library in all the room under it (the Spectrum and
            # the Scope are a click away in its header)
            mon_h = min(0.5 * right.height, right.width * 9.0 / 16.0)
            mon, lower = _split(win, right, 'HORIZONTAL', 1.0 - mon_h / right.height)
            monitor_area(mon)
            scope_area(lower, 'Scope Spectrum', 'SHOTS')
            ensure_shots_view()
            return True
        return True

    return step


def layout_main(win, props_frac=0.27, log=print):
    """The Mixxer workspace for Mixxer: the 3D view (the camera monitor) with the timeline under it, and a wide
    column on the right: the Outliner over the Properties editor, whose music tab holds every Mixxer setting now that
    the 3D view's sidebar is gone. Same steps as layout_studio: returns step() to call until it returns True."""
    v3d = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height, default=None)
    if v3d is None:
        return lambda: True
    st = {'phase': 'close', 'tries': 0, 'main': v3d.as_pointer()}

    def get(ptr):
        return next((a for a in win.screen.areas if a.as_pointer() == ptr), None)

    def step():
        st['tries'] += 1
        ph = st['phase']
        if ph == 'close':
            if st['tries'] > 40 or _close_all_but(win, st['main'], log):
                st['phase'] = 'wait_main'
            return False
        if ph == 'wait_main':
            main = get(st['main'])
            if main is None:
                return True
            if main.width < 64 or main.height < 64:
                return False
            ui = bpy.context.preferences.system.ui_scale or 1.0
            H = float(main.height)
            others = [a for a in win.screen.areas if a.as_pointer() != st['main']]
            _, col = _split(win, main, 'VERTICAL', 1.0 - props_frac)
            _, tl = _split(win, main, 'HORIZONTAL', min(0.2, max(64.0 * ui, 0.07 * H) / H))
            tl.type = 'DOPESHEET_EDITOR'
            try:
                tl.ui_type = 'TIMELINE'
            except Exception:
                try:
                    tl.spaces.active.ui_mode = 'TIMELINE'
                except Exception:
                    pass
            properties_area(col)
            for a in others:
                log('Mixxer layout: an area stayed:', a.type)
            st['col'] = col.as_pointer()
            st['phase'] = 'col'
            return False
        if ph == 'col':
            col = get(st.get('col'))
            if col is None:
                return True
            if col.width < 8 or col.height < 8:
                return False
            out, props = _split(win, col, 'HORIZONTAL', 0.80)
            out.type = 'OUTLINER'
            properties_area(props)
            return True
        return True

    return step


_SEEN = set()


def ensure_shots_view():
    """The Studio's view under the monitor shows the Shots library (moving previews to drag onto the camera tracks):
    once per file, so a file from before it gets it too; after that it stays as you set it (its header switches it
    back to the Spectrum)."""
    from . import audioview
    t = bpy.data.node_groups.get('Scope Spectrum')
    if t is None or t.bl_idname != audioview.TREE or t.get('mx_shots_v'):
        return False
    t['mx_shots_v'] = 1
    if t.mx_mode == 'SPECTRUM':
        t.mx_mode = 'SHOTS'
    return True


SCOPE_GONE = 'mx_noscope_v'      # on a Studio workspace: drop_scope has looked at it


def _scope_tree(a):
    """The Audio Scope tree an area shows, or None."""
    from . import audioview
    if a.type != 'NODE_EDITOR':
        return None
    sp = a.spaces.active
    if getattr(sp, 'tree_type', '') != audioview.TREE:
        return None
    return sp.node_tree


def _scope_and_shots(scr):
    shots = vec = None
    for a in scr.areas:
        t = _scope_tree(a)
        if t is None:
            continue
        if t.name.startswith('Scope Vector') and t.mx_mode == 'SCOPE':
            vec = a
        elif t.name.startswith('Scope Spectrum') and t.mx_mode == 'SHOTS':
            shots = a
    return shots, vec


def drop_scope(win, log=print):
    """A Studio from before has the Scope (the vectorscope) under the Shots view: the Shots view takes its room, so
    more shots show to drag in. Once per Studio, and only while the Scope sits right under the Shots view, as wide as
    it (a layout made by hand stays as it is); the Scope is still a click away in the view's header.
    -> True when the Scope went, False when there was nothing to do, None to try again (sizes not there yet)."""
    ws = win.workspace
    if ws is None or not ws.name.startswith(STUDIO) or ws.get(SCOPE_GONE):
        return False
    scr = win.screen
    shots, vec = _scope_and_shots(scr)
    if vec is None or shots is None:
        ws[SCOPE_GONE] = 1
        return False
    if min(vec.width, vec.height, shots.width, shots.height) < 8:
        return None
    px = float(getattr(bpy.context.preferences.system, 'pixel_size', 1.0) or 1.0)
    tol = 3.0 * px + 2.0                 # (neighbouring areas keep a pixel or two of the screen's edge between them)
    under = abs(vec.x - shots.x) <= tol and abs(vec.width - shots.width) <= tol and \
        abs((vec.y + vec.height) - shots.y) <= tol
    if not under:
        ws[SCOPE_GONE] = 1
        log('Mixxer Studio: the Scope is not right under the Shots view (Scope %s, Shots %s): left as it is' % (
            (vec.x, vec.y, vec.width, vec.height), (shots.x, shots.y, shots.width, shots.height)))
        return False
    h0 = shots.height
    vp_ = vec.as_pointer()
    src = (shots.x + shots.width // 2, shots.y + shots.height // 2)
    dst = (vec.x + vec.width // 2, vec.y + vec.height // 2)
    try:                    # the Shots view (source) takes over the Scope (target)
        with bpy.context.temp_override(window=win, screen=scr, area=shots):
            bpy.ops.screen.area_join(source_xy=src, target_xy=dst)
    except Exception as e:
        log('Mixxer Studio: join failed (%s), closing the Scope' % e)
    if any(a.as_pointer() == vp_ for a in scr.areas):
        a_vec = next(a for a in scr.areas if a.as_pointer() == vp_)
        try:
            with bpy.context.temp_override(window=win, screen=scr, area=a_vec):
                bpy.ops.screen.area_close()
        except Exception as e:
            log('Mixxer Studio: could not close the Scope:', e)
            ws[SCOPE_GONE] = 1
            return False
    ws[SCOPE_GONE] = 1
    shots2, vec2 = _scope_and_shots(scr)
    if shots2 is None and vec2 is not None:          # (the area that stayed was the Scope's: it shows the Shots)
        from . import audioview
        t = audioview.ensure_tree('Scope Spectrum', 'SHOTS')
        t.mx_mode = 'SHOTS'
        vec2.spaces.active.node_tree = t
        shots2, vec2 = vec2, None
    gone = vec2 is None
    log('Mixxer Studio: %s (the Shots view was %d px high)' % (
        'the Shots view takes the Scope\'s room' if gone else 'the Scope could not go', h0))
    return gone


def ensure_monitors():
    """Blender saves 3D views in Solid shading, so the Studio's monitor goes back to the rendered camera view the
    first time it shows in a session (after that it is left as the user sets it). A Studio from before loses the
    Scope under the Shots view (drop_scope)."""
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        ws = w.workspace
        if ws is None or not ws.name.startswith(STUDIO):
            continue
        try:
            ensure_shots_view()
        except Exception as e:
            print('Mixxer Shots view:', e)
        try:
            if drop_scope(w):
                continue            # (the areas changed: the monitor on the next round)
        except Exception as e:
            print('Mixxer Studio (Scope):', e)
        for a in w.screen.areas:
            if a.type != 'VIEW_3D' or a.as_pointer() in _SEEN or a.width < 8:
                continue
            _SEEN.add(a.as_pointer())
            sp = a.spaces.active
            try:
                sp.shading.type = 'RENDERED'
                sp.region_3d.view_perspective = 'CAMERA'
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg is not None:
                    with bpy.context.temp_override(window=w, area=a, region=reg):
                        bpy.ops.view3d.view_center_camera()
            except Exception as e:
                print('Mixxer monitor:', e)


# ------------------------------------------------------------------------------------ build in steps (timer)
def _window(ptr):
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        if w.as_pointer() == ptr:
            return w
    return None


def build_studio(win, done=None, back_to_main=True, log=print):
    """Duplicate the window's workspace, lay the copy out as the Studio, optionally switch back. `done(ok)` runs at
    the end. Returns at once; the work happens on a timer over a few event-loop iterations."""
    src = win.workspace
    names = {w.name for w in bpy.data.workspaces}
    with bpy.context.temp_override(window=win):
        bpy.ops.workspace.duplicate()
    new = [w for w in bpy.data.workspaces if w.name not in names]
    if not new:
        log('Studio: could not duplicate the workspace')
        if done:
            done(False)
        return
    st = {'ws': new[0].name, 'src': src.name, 'step': 'show', 'tries': 0, 'win': win.as_pointer(), 'ok': True}
    win.workspace = new[0]

    def end(ok):
        if done:
            done(ok)
        return None

    def tick():
        w = _window(st['win'])
        st['tries'] += 1
        if w is None or st['tries'] > 300:
            log('Studio: gave up at', st['step'])
            return end(False)
        step = st['step']
        if step == 'show':
            if w.workspace is None or w.workspace.name != st['ws']:
                return 0.05
            ws = w.workspace
            old = bpy.data.workspaces.get(STUDIO)
            if old is not None and old != ws:
                old.name = STUDIO + ' (old)'
            ws.name = STUDIO
            st['ws'] = STUDIO
            try:
                st['finish'] = layout_studio(w, log=log)
            except Exception as e:
                import traceback
                traceback.print_exc()
                log('Studio layout failed:', e)
                st['ok'] = False
                st['finish'] = None
            st['step'] = 'finish'
            return 0.05
        if step == 'finish':
            fin = st.get('finish')
            try:
                if fin is not None and not fin():
                    return 0.05
            except Exception as e:
                import traceback
                traceback.print_exc()
                log('Studio layout (side column) failed:', e)
                st['ok'] = False
            log('Studio areas:', [(a.type, a.ui_type) for a in w.screen.areas])
            if not back_to_main:
                return end(st['ok'])
            try:  # Studio to the front now, the main workspace in front of it once it shows again
                with bpy.context.temp_override(window=w):
                    bpy.ops.workspace.reorder_to_front()
            except Exception as e:
                log('reorder:', e)
            w.workspace = bpy.data.workspaces.get(st['src']) or w.workspace
            st['step'] = 'back'
            return 0.05
        if w.workspace is None or w.workspace.name != st['src']:
            return 0.05
        # tab order: the main workspace first, the Studio right after it
        try:
            with bpy.context.temp_override(window=w):
                bpy.ops.workspace.reorder_to_front()
        except Exception as e:
            log('reorder:', e)
        return end(st['ok'])

    bpy.app.timers.register(tick, first_interval=0.05)


# ------------------------------------------------------------------------------------ open / append
def assign_scopes(win):
    """An appended Studio's scope editors arrive without their trees (appending a workspace doesn't bring the node
    trees its editors show), so each would fall back to the same Tracks view: give each its view by where it sits in
    the template's layout. -> True when done, False to call again once the areas have their sizes."""
    from . import audioview
    scopes = [a for a in win.screen.areas if a.type == 'NODE_EDITOR' and
              getattr(a.spaces.active, 'tree_type', '') == audioview.TREE]
    if not scopes:
        return True
    if any(a.width < 8 or a.height < 8 for a in scopes):
        return False
    W = float(max(1, win.width))
    top = lambda a: a.y + a.height                                       # noqa: E731
    roles = {}
    bars = [a for a in scopes if a.width > 0.8 * W]
    cb = max(bars, key=top) if bars else None
    if cb is not None:
        roles[cb.as_pointer()] = ('Scope Control', 'CONTROL')
    rest = [a for a in scopes if a is not cb]
    rest.sort(key=lambda a: -a.width)
    center = sorted(rest[:2], key=top, reverse=True) if len(rest) >= 2 and \
        rest[1].width > 1.5 * (rest[2].width if len(rest) > 2 else 0) else []
    for a, role in zip(center, (('Scope Tracks', 'TRACKS'), ('Scope Mixer', 'MIXER'))):
        roles[a.as_pointer()] = role
    side = sorted((a for a in rest if a.as_pointer() not in roles), key=top, reverse=True)
    for a, role in zip(side, (('Scope Spectrum', 'SHOTS'), ('Scope Vector', 'SCOPE'))):    # (an older template's
        roles[a.as_pointer()] = role                                                        # Scope: drop_scope)
    for a in scopes:
        name, mode = roles.get(a.as_pointer(), ('Scope Overview', 'OVERVIEW'))
        sp = a.spaces.active
        t = audioview.ensure_tree(name, mode)
        if sp.node_tree != t:
            sp.node_tree = t
        a.tag_redraw()
    return True


def _assign_later(win_ptr, tries=60):
    st = {'n': 0}

    def tick():
        st['n'] += 1
        w = _window(win_ptr)
        if w is None or w.workspace is None or not w.workspace.name.startswith(STUDIO) or st['n'] > tries:
            return None
        try:
            return None if assign_scopes(w) else 0.05
        except Exception as e:
            print('Mixxer Studio views:', e)
            return None
    bpy.app.timers.register(tick, first_interval=0.05)


def template_startup():
    """The Mixxer template's startup.blend (bundled app or the source checkout)."""
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(os.path.dirname(os.path.dirname(here)), 'startup.blend'),               # template/src/mixxer
             os.path.join(os.path.dirname(os.path.dirname(here)), 'app_template', 'Mixxer', 'startup.blend')]
    try:
        cands += [os.path.join(p, 'Mixxer', 'startup.blend') for p in bpy.utils.app_template_paths()]
    except Exception:
        pass
    return next((c for c in cands if os.path.isfile(c)), None)


_CAME_FROM = {}


class MIXXER_OT_open_studio(bpy.types.Operator):
    """Open the Studio: the song as Logic-style tracks, a mixer and an LCD, with stems, hit detection, tempo and
    sections to adjust when the visuals don't follow the music the way you want"""
    bl_idname = 'mixxer.open_studio'
    bl_label = 'Open Studio'

    back: bpy.props.BoolProperty(name='Back to Mixxer', default=False, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        if props.back:
            return 'Back to the Mixxer workspace (the 3D view)'
        return cls.__doc__

    def execute(self, context):
        win = context.window
        if win is None:
            return {'CANCELLED'}
        if self.back:   # Mixxer's own workspace; in a file of another kind, the one you came from (or Layout)
            d = bpy.data.workspaces
            ws = d.get(MAIN) or d.get(_CAME_FROM.get(win.as_pointer(), '')) or d.get('Layout') or \
                next((w for w in d if not w.name.startswith(STUDIO)), None)
            if ws is not None:
                win.workspace = ws
            return {'FINISHED'}
        if context.scene.get('mx_live'):
            self.report({'WARNING'}, 'Stop streaming first: the Studio works on a song')
            return {'CANCELLED'}
        if win.workspace is not None and not win.workspace.name.startswith(STUDIO):
            _CAME_FROM[win.as_pointer()] = win.workspace.name
        ws = bpy.data.workspaces.get(STUDIO)
        if ws is not None:
            win.workspace = ws
            try:
                ensure_shots_view()
            except Exception as e:
                print('Mixxer Shots view:', e)
            return {'FINISHED'}
        path = template_startup()
        if path:
            try:
                bpy.ops.workspace.append_activate(idname=STUDIO, filepath=path)
                _assign_later(win.as_pointer())
                return {'FINISHED'}
            except Exception as e:
                self.report({'WARNING'}, 'Could not load the Studio from the template (%s); building it' % e)
        build_studio(win, back_to_main=False)
        return {'FINISHED'}


CLASSES = [MIXXER_OT_open_studio]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
