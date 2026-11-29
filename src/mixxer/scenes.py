"""Song Scenes: Logic's arrangement and chord tracks driving the picture.

Camera follows the arrangement
  Every section of the arrangement gets its own shot, the way a video editor cuts on the song's parts: the intro
  drifts wide, a build pushes in, the drop orbits close and fast with more punch, a break holds still and wide, the
  outro pulls away. The camera rig's knobs (MX_CamCtrl) are keyframed at the section starts (a build ramps), so it
  plays live, scrubs and renders exactly; each section also turns to a new angle. Base values are the Look's own
  framing (remembered while this is on).

Chord colours
  The accent follows the chord track: each chord root gets its own hue around the circle of fifths (neighbouring
  chords get neighbouring colours), minor chords a deeper shade. The visualizers, the environment's accent lights
  and materials and the stage's rim lights are keyframed at the chord changes. Off: back to the accent colour.
"""
import json
import math

import bpy
from bpy.props import EnumProperty, FloatProperty

from . import bake, transport

CAM_KEYS = ('mode', 'bars_per_orbit', 'orbit_dir', 'orbit_offset', 'orbit_range', 'radius', 'height', 'target_z',
            'lens', 'punch', 'shake', 'drift', 'drop_zoom')
# per section label: the shot. Numbers scale the Look's own value; a pair ramps over the section; mode is the
# rig's mode (0 orbit, 1 static, 2 drift)
SHOTS = {
    'Intro': {'mode': 2, 'radius': 1.35, 'height': 1.6, 'lens': 0.85, 'punch': 0.4, 'drift': 1.5},
    'Build': {'mode': 0, 'bars_per_orbit': 0.6, 'orbit_range': 0.7, 'radius': (1.3, 0.82), 'punch': 0.8,
              'height': (1.2, 0.8)},
    'Drop': {'mode': 0, 'bars_per_orbit': 0.35, 'orbit_range': 1.8, 'radius': 0.82, 'lens': 0.82, 'punch': 2.0,
             'shake': 2.0, 'drop_zoom': 1.3},
    'Main': {'mode': 0, 'radius': 0.95, 'orbit_range': 1.3, 'punch': 1.4},
    'Groove': {'mode': 0, 'radius': 1.0, 'orbit_range': 1.2},
    'Break': {'mode': 1, 'radius': 1.45, 'height': 0.6, 'lens': 1.25, 'punch': 0.3, 'shake': 0.3},
    'Verse': {'mode': 2, 'radius': 1.15, 'lens': 1.1, 'drift': 1.2},
    'Outro': {'mode': 2, 'radius': (1.3, 1.9), 'height': (1.4, 2.4), 'lens': 0.85, 'punch': 0.2},
}
ANGLES = [0.0, 32.0, -28.0, 18.0, -40.0, 24.0, -14.0, 38.0]
PCS = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


# ====================================================================================== keyframes
def _set_keys(idb, path, index, keys):
    """keys: [(frame, value, interpolation)] -> a fresh F-curve on idb (replacing ours or anyone's on that path)."""
    fcs = bake._fcurves(idb)
    fc = fcs.find(path, index=index)
    if fc is not None:
        fcs.remove(fc)
    fc = fcs.new(path, index=index)
    fc.keyframe_points.add(len(keys))
    for kp, (f, v, it) in zip(fc.keyframe_points, keys):
        kp.co = (f, v)
        kp.interpolation = it
        kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
    fc.update()
    return fc


def _drop_keys(idb, paths):
    """Remove the F-curves on these (path, index) pairs."""
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return
    try:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
    except Exception:
        cb = None
    if cb is None:
        return
    for p, i in paths:
        fc = cb.fcurves.find(p, index=i)
        if fc is not None:
            cb.fcurves.remove(fc)


def _sections(scene):
    return [s for s in (bake.song_cached(scene) or {}).get('sections', []) if s.get('end', 0) > s.get('start', 0)]


# ====================================================================================== camera follows the arrangement
def cams_on(scene):
    return bool(scene.get('mx_scene_cams', False))


def _cam_base(ctrl):
    raw = ctrl.get('mx_scene_cam_base')
    if raw:
        try:
            return json.loads(raw)
        except Exception:
            pass
    return {k: float(ctrl[k]) for k in CAM_KEYS if k in ctrl.keys()}


def section_cameras(scene, on=True):
    """Key the camera rig per section (on) or take the keys away and put the Look's framing back (off)."""
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        return 0
    base = _cam_base(ctrl)
    _drop_keys(ctrl, [('["%s"]' % k, 0) for k in CAM_KEYS])
    if not on:
        for k, v in base.items():
            if k in ctrl.keys():
                ctrl[k] = v
        if 'mx_scene_cam_base' in ctrl.keys():
            del ctrl['mx_scene_cam_base']
        scene['mx_scene_cams'] = False
        ctrl.update_tag()
        return 0
    ctrl['mx_scene_cam_base'] = json.dumps(base)
    secs = _sections(scene)
    if not secs:
        return 0
    keys = {k: [] for k in CAM_KEYS if k in base}
    for i, s in enumerate(secs):
        shot = SHOTS.get(s.get('label'), SHOTS['Main'])
        f0 = transport.frame_at(scene, s['start'])
        f1 = max(f0 + 1, transport.frame_at(scene, s['end']) - 1)
        for k in keys:
            b = base[k]
            if k == 'mode':
                mv = int(shot.get('mode', b))
                if mv == 0:                     # an orbiting shot keeps the song-following orbit when it is on
                    from . import orbits
                    mv = orbits.orbit_mode(scene)
                keys[k].append((f0, float(mv), 'CONSTANT'))
                continue
            if k == 'orbit_offset':
                keys[k].append((f0, b + ANGLES[i % len(ANGLES)], 'CONSTANT'))
                continue
            if k == 'orbit_dir':
                keys[k].append((f0, b if i % 2 == 0 else -b, 'CONSTANT'))
                continue
            m = shot.get(k, 1.0)
            lim = {'lens': (14.0, 135.0), 'bars_per_orbit': (1.0, 128.0), 'orbit_range': (0.0, 360.0),
                   'radius': (1.0, 80.0)}.get(k, (-1e9, 1e9))
            if isinstance(m, tuple):
                keys[k].append((f0, min(lim[1], max(lim[0], b * m[0])), 'LINEAR'))
                keys[k].append((f1, min(lim[1], max(lim[0], b * m[1])), 'CONSTANT'))
            else:
                keys[k].append((f0, min(lim[1], max(lim[0], b * m)), 'CONSTANT'))
    for k, ks in keys.items():
        _set_keys(ctrl, '["%s"]' % k, 0, ks)
    scene['mx_scene_cams'] = True
    ctrl.update_tag()
    scene.frame_set(scene.frame_current)
    return len(secs)


# ====================================================================================== chord colours
def chords_on(scene):
    return bool(scene.get('mx_chord_colors', False))


def chord_rgb(name, sat=0.85):
    """A chord's colour (linear RGB): its root around the circle of fifths, minor deeper. None for no chord."""
    if not name or name in ('N', 'X', '-'):
        return None
    pc = PCS.get(name[0].upper())
    if pc is None:
        return None
    rest = name[1:]
    if rest.startswith('#'):
        pc, rest = (pc + 1) % 12, rest[1:]
    elif rest.startswith('b'):
        pc, rest = (pc - 1) % 12, rest[1:]
    minor = rest.startswith('m') and not rest.startswith('maj')
    hue = ((pc * 7) % 12) / 12.0
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(hue, 0.95 if minor else sat, 0.72 if minor else 1.0)
    return tuple(c ** 2.2 for c in (r, g, b))         # display colour -> linear


def _hot(rgb):
    return tuple(c + (1.0 - c) * 0.5 for c in rgb)


def _targets():
    """(id, path, kind) for everything that wears the accent: viz and environment materials' MX Accent / MX Hot,
    environment lights with an accent role and the stage's rim and strobe lights."""
    out = []
    for m in bpy.data.materials:
        nt = getattr(m, 'node_tree', None)
        if nt is None or not m.users or not (m.name.startswith('MX_Viz') or m.get('mx_env') or
                                             m.name.startswith('MX_Label')):
            continue
        for nm, kind in (('MX Accent', 'acc'), ('MX Hot', 'hot')):
            n = nt.nodes.get(nm)
            if n is not None and n.type == 'RGB':
                out.append((nt, 'nodes["%s"].outputs[0].default_value' % nm, kind, 4))
    for o in bpy.data.objects:
        if o.type != 'LIGHT':
            continue
        role = o.get('mx_color_role')
        if o.name in ('L_Rim_Accent_L', 'L_Rim_Accent_R') or role == 'accent':
            out.append((o.data, 'color', 'acc', 3))
        elif o.name == 'L_Strobe' or role == 'hot':
            out.append((o.data, 'color', 'hot', 3))
    return out


def chord_colors(scene, on=True, fade=2):
    """Key the accent to the chord track (on), or remove those keys and put the accent colour back (off)."""
    tg = _targets()
    for idb, path, kind, n in tg:
        _drop_keys(idb, [(path, i) for i in range(n)])
    if not on:
        scene['mx_chord_colors'] = False
        try:
            from .props import apply_palette
            apply_palette(bpy.context, scene.get('mx_palette', 'BLOOD'))
        except Exception as e:
            print('Mixxer chord colours off:', e)
        return 0
    chords = (bake.song_cached(scene) or {}).get('chords') or []
    seq = []
    last = None
    for c in chords:
        rgb = chord_rgb(c.get('chord'))
        if rgb is None or rgb == last:
            continue
        seq.append((transport.frame_at(scene, c['start']), rgb))
        last = rgb
    if not seq:
        scene['mx_chord_colors'] = False
        return 0
    for idb, path, kind, n in tg:
        for i in range(n):
            ks = []
            for k, (f, rgb) in enumerate(seq):
                col = (rgb if kind == 'acc' else _hot(rgb)) + (1.0,)
                if k and fade and f - fade > ks[-1][0]:
                    ks.append((f - fade, ks[-1][1], 'LINEAR'))      # a short blend into the new chord
                elif ks and f <= ks[-1][0]:
                    continue
                ks.append((f, col[i], 'CONSTANT'))
            _set_keys(idb, path, i, ks)
    scene['mx_chord_colors'] = True
    scene.frame_set(scene.frame_current)
    return len(seq)


def refresh(scene):
    """After the Look or the environment changed: the new materials and lights get the keys too."""
    if chords_on(scene):
        chord_colors(scene, True)


# ====================================================================================== operator
class MIXXER_OT_song_scenes(bpy.types.Operator):
    """Song Scenes: the arrangement and chord tracks drive the picture"""
    bl_idname = 'mixxer.song_scenes'
    bl_label = 'Song Scenes'
    bl_options = {'REGISTER', 'UNDO'}
    what: EnumProperty(items=[('CAMERA', 'Camera follows the arrangement', 'A new shot for every section: the '
                                         'intro drifts wide, builds push in, the drop orbits close and fast, '
                                         'breaks hold still'),
                              ('CHORDS', 'Chord colours', 'The accent colour follows the chord track (each root '
                                         'its own hue, minor chords deeper)')])
    state: EnumProperty(items=[('TOGGLE', 'Toggle', ''), ('ON', 'On', ''), ('OFF', 'Off', '')], default='TOGGLE')

    @classmethod
    def description(cls, context, props):
        return next((i.description for i in props.bl_rna.properties['what'].enum_items
                     if i.identifier == props.what), '')

    def execute(self, context):
        sc = context.scene
        cur = cams_on(sc) if self.what == 'CAMERA' else chords_on(sc)
        on = (not cur) if self.state == 'TOGGLE' else self.state == 'ON'
        if self.what == 'CAMERA':
            n = section_cameras(sc, on)
            msg = ('Camera: a new shot on each of %d sections' % n) if on and n else 'Camera: the Look\'s own framing'
            if on and not n:
                self.report({'WARNING'}, 'No sections in this song')
                return {'CANCELLED'}
        else:
            n = chord_colors(sc, on)
            msg = ('Colours follow %d chord changes' % n) if on and n else 'Colours: the accent again'
            if on and not n:
                self.report({'WARNING'}, 'No chords detected in this song')
                return {'CANCELLED'}
        sc.mixxer.status = msg
        self.report({'INFO'}, msg)
        try:
            from . import audioview
            audioview.tag_scopes()
        except Exception:
            pass
        return {'FINISHED'}


CLASSES = [MIXXER_OT_song_scenes]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
