"""v32: Preset Settings, the window under the Presets (round 5: "for each of the presets can we have the colors and
other relevant effects be adjustable in a window below the presets? right now there is a basic color selector but it
only effects on part of the preset and the extra colors are redundant with a color wheel").

  Colour   every colour the scene is made of - each visualizer's surface colours (accent, peaks, cool, fire, metal
           and the rest), the rig's lights, its haze and its clouds' glow - each a colour wheel, grouped by what it
           belongs to; and Hue / Saturation / Glow over all of them at once. Each colour is turned from where it was
           when the preset (or Look) was put on, so they keep their relations, and a colour you change by hand is
           where the next turn starts from (adjust: the base it was turned from is worked back from it).
  Effects  what makes the preset move and shine, for each visualizer that has it: its flight, roll and twist, the
           hits' light, the surface's CRT, dashes and lines; the air (haze, bloom) and the lens.
  Shape    a customizer for the kinds whose shape is the point: the terrain (relief, hills, valley, the song's height,
           width, floor, wrap and twist), the tile flight's swell, the crackle's glow, the shard rings.

The list of colours is gathered when a preset or a Look is put on (defaults.apply, the Look operator), and again
from a timer when the panel finds the scene changed under it (another visualizer, another rig).

v55 (the clean-up before the presets were finished: "make sure ... that all the presets are dynamic and editable in
terms of color shape etc given the certain presets natures"). Every preset was put on and every control here turned,
the picture rendered before and after (tests/tool_v55_audit.py); what the audit found is what changed:
  - only what can change the picture is listed. A surface carries every surface's knobs (the accent, the peaks'
    colour, the roughness ...) whether or not it draws with them, and some only count while another is up: a colour
    or a knob is listed when its node leads to the surface's output with the constants folded
    (materials.knob_live); a light's colour while the light is lit and something in the scene takes light
    (an emission does not); the haze's colour while there is haze and a light to show it; its glow while it glows;
    of a visualizer's inputs under Effects the ones Blender itself counts as used with the others as they are set
    (NodesModifier.is_input_used: a turn's length counts for nothing while no corner is set to turn);
  - the set is part of the preset: the colours of the set's pieces beside the visualizers', and every knob of the
    stage (the Environment's and the rig's own) under Effects, not three of them. A preset that is all set and no
    visualizer (Cable Throat) has its settings here like any other;
  - a preset whose colours are not knobs - drawn from a picture, a ramp inside it, an FX Playlist design - is
    turned as a whole picture: Hue and Saturation then work on the compositor's own node, so no preset is left
    without a colour to change;
  - Shape & Motion, for every visualizer of every preset: all of its own inputs under its group's own panels (what
    the Visualizers panel's Shape & Motion shows), closed until wanted, the inputs that count for nothing as the
    others are set greyed out - so a preset's shape, motion and light can be changed from its own window whatever
    kind it is;
  - a control that is wired in but changed nothing in a preset when it was tested as it is built is drawn folded
    away under its section, 'No effect in this preset' (adjust_quiet.QUIET, written from the audit): within reach,
    out of the way.
"""
import colorsys
import json
import time

import bpy
from bpy.props import BoolProperty, CollectionProperty, FloatProperty, FloatVectorProperty, PointerProperty, \
    StringProperty
from bpy.types import PropertyGroup

from .viz import layers, materials

COLOR_KNOBS = (('MX Accent', 'Accent'), ('MX Hot', 'Peaks'), ('MX Cool', 'Cool'), ('MX Fire', 'Fire'),
               ('MX Metal', 'Metal'), ('MX Fire Core', 'Fire Core'), ('MX Smoke', 'Smoke'), ('MX CO2', 'CO2'))
# the visualizer inputs that make a preset move and shine (shown where a visualizer has them)
MOTION = ('Speed (m/s)', 'Speed (tiles per beat)', 'Speed (walls per beat)', 'Speed (rings per beat)', 'Speed',
          'Ease', 'Roll (turns per bar)', 'Twist (turns per 100 m)', 'Beat Twist', 'Kick Twist', 'Corner Every (beats)',
          'Turn Beats', 'Bars per Lap', 'Ring Step', 'Turn (turns per 16 bars)', 'Tilt')
HITS = ('Hit Glow', 'Kick Glow', 'Snare Hits', 'Band Glow', 'Rest', 'Drop Glow', 'Light Speed', 'Kick Push',
        'Kick Ripple', 'Bass Swell', 'Ring', 'Bolts', 'Dashes', 'Fade (m)')
SURF = (('MX CRT', 'CRT'), ('MX Dash', 'Dashes'), ('MX Dashes', 'Dashes a Streak'), ('MX Lines', 'Lines'),
        ('MX Line', 'Line Width'), ('MX Hill', 'Hilltops'), ('MX Plates', 'Plates'), ('MX Seam', 'Seam Width'),
        ('MX Plate Glow', 'Plate Flash'), ('MX Roughness', 'Roughness'))
# the kinds with a shape customizer of their own: (title, inputs)
SHAPE = {
    'MX HoloTerrain': ('Terrain', ('Relief', 'Hill Scale', 'Valley', 'Song Height', 'Width', 'Floor', 'Wrap',
                                   'Twist (turns per 100 m)', 'Roll (turns per bar)', 'Speed (m/s)', 'Front')),
    'MX WavyTiles': ('Tiles', ('Swell', 'Swell Scale', 'Swell Speed', 'Bass Swell', 'Kick Ripple', 'Gap',
                               'Thickness', 'Height', 'Glowing', 'HUD Tiles', 'Tilt')),
    'MX CracklePlain': ('Plain', ('Glow Radius', 'Bass Breath', 'Ring', 'Ring Speed', 'Ring Reach', 'Kick Plates',
                                  'Turn (turns per 16 bars)')),
    'MX ShardRings': ('Rings', ('Keep', 'Shard Size', 'Thickness', 'Kick Push', 'Ring Step', 'Bars per Lap',
                                'Lit Shards', 'Kick Shards', 'Warm')),
    'MX RingTunnel': ('Tunnel', ('Corners', 'Corner Every (beats)', 'Turn Beats', 'Corner Radius', 'Turn Up',
                                 'Sleeve')),
}
# the stage's knobs by the names Preset Settings has always shown them under (the rest by their own)
STAGE_LABELS = {'haze_density': 'Haze', 'cam_lights': 'Lights Riding With You', 'key_light': 'Key Light',
                'fill_light': 'Fill Light'}
# the stage's knobs that are a light's power (they count for nothing while nothing takes light)
LIGHT_KNOBS = ('cam_lights', 'key_light', 'fill_light')
LIGHT_ENDS = ('_light', '_lights')
_GUARD = {'on': False, 'queued': False}
_KEEP = {}                                      # (answers kept for a moment: a redraw asks the same thing often)
TRACE = None            # (the audit: a list here is given every control drawn - (id, owner, property, quiet, greyed))
# inputs that wait on another where Blender's own answer does not say so (the audit: dead in every ring tunnel with
# Corners at 0): {(group, input): the input that must be up}
GATES = {('MX RingTunnel', 'Corner Radius'): 'Corners', ('MX RingTunnel', 'Turn Up'): 'Corners'}


# ------------------------------------------------------------------------------------ colour maths
def _srgb(c):
    c = max(0.0, float(c))
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1.0 / 2.4) - 0.055


def _lin(c):
    c = max(0.0, float(c))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def shift(rgb, hue, sat):
    """A linear colour turned hue degrees round the wheel and its saturation x sat (in display space: the turn
    keeps how light it looks)."""
    h, s, v = colorsys.rgb_to_hsv(*[min(1.0, _srgb(c)) for c in rgb[:3]])
    r, g, b = colorsys.hsv_to_rgb((h + hue / 360.0) % 1.0, min(1.0, s * sat), v)
    return (_lin(r), _lin(g), _lin(b))


def unshift(rgb, hue, sat):
    h, s, v = colorsys.rgb_to_hsv(*[min(1.0, _srgb(c)) for c in rgb[:3]])
    r, g, b = colorsys.hsv_to_rgb((h - hue / 360.0) % 1.0, min(1.0, s / sat) if sat > 1e-4 else s, v)
    return (_lin(r), _lin(g), _lin(b))


# ------------------------------------------------------------------------------------ what the colours are
def _slot(it):
    """(owner, attribute) of an item's colour, or None when it has gone."""
    try:
        if it.kind == 'MAT':
            s = materials.knob(bpy.data.materials.get(it.target), it.knob)
            return (s, 'default_value') if s is not None else None
        if it.kind == 'LIGHT':
            o = bpy.data.objects.get(it.target)
            return (o.data, 'color') if o is not None and o.type == 'LIGHT' else None
        if it.kind == 'VOL':
            m = bpy.data.materials.get(it.target)
            node, sock = it.knob.split('|')
            n = m.node_tree.nodes.get(node) if m is not None and m.node_tree else None
            s = n.inputs.get(sock) if n is not None else None
            return (s, 'default_value') if s is not None else None
    except Exception:
        return None
    return None


def _get(it):
    s = _slot(it)
    return tuple(getattr(*s))[:3] if s else None


def _set(it, rgb):
    s = _slot(it)
    if not s:
        return
    owner, attr = s
    cur = getattr(owner, attr)
    setattr(owner, attr, tuple(rgb[:3]) + ((cur[3],) if len(cur) > 3 else ()))


def _layer_mats(o):
    out = []
    m = layers.viz_mod(o)
    for nm in ('Material', 'Logo Material', 'Sleeve Material'):
        try:
            mat = layers.get_input(m, nm)
            if nm == 'Sleeve Material' and float(layers.get_input(m, 'Sleeve Surface')) < 0.5:
                mat = None                  # (v43: a sleeve in a surface of its own shows its colours too)
        except Exception:
            mat = None
        if mat is not None and mat.node_tree and mat not in out:
            out.append(mat)
    return out


def _lights():
    return [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.startswith('MX_')
            and not o.name.startswith(('MX_Beat', 'MX_Shot')) and not o.hide_render]


def _kept(key, make, secs=0.15):
    """make()'s answer, kept a moment (a redraw asks for it many times; what it reads may be changed between)."""
    now = time.monotonic()
    hit = _KEEP.get(key)
    if hit is not None and now - hit[0] < secs:
        return hit[1]
    v = make()
    _KEEP[key] = (now, v)
    return v


def _power(o):
    """A light that gives light: with power, or its power driven or keyed (the song may be between its hits)."""
    try:
        ad = o.data.animation_data
        return bool(ad and (ad.drivers or ad.action)) or float(o.data.energy) > 1e-6
    except Exception:
        return True


def _lit(o):
    """v55: a light that can show its colour - in the scene, not hidden, with power."""
    try:
        if o.hide_viewport and o.hide_render:
            return False
        if not o.users_collection:
            return False
        return _power(o)
    except Exception:
        return True


def _set_pieces():
    """v55: the set's pieces that show - the Environment's and the rig's meshes - each with the surfaces it wears:
    [(object, [materials])]. (The air is not a piece: the haze and the clouds are volumes, listed as Air.)"""
    from .viz import envs
    out = []
    for o in envs.env_objects():
        try:
            if o.type != 'MESH' or o.hide_render or not o.users_collection:
                continue
            mats = _layer_mats(o) if o.get('mx_style') and layers.viz_mod(o) is not None else []
            for m in o.data.materials:
                if m is not None and m.node_tree and m not in mats:
                    mats.append(m)
            if mats:
                out.append((o, mats))
        except Exception:
            continue
    return out


def _piece_name(o):
    return o.name.replace('MX_Env_', '').replace('MX_Rig_', '').replace('MX_', '').replace('_', ' ')


def _takes_light():
    """v55: does anything that shows answer to a light - a visualizer's surface, a set piece, the floor, the air? A
    scene of emissions alone does not: its lights' colours and powers change nothing. (An object whose surfaces
    can't be read - set inside a node group - counts as taking light.)"""
    def make():
        try:
            for o in bpy.context.scene.objects:
                if o.hide_render or o.type not in ('MESH', 'CURVE', 'CURVES', 'POINTCLOUD', 'VOLUME'):
                    continue
                mats = []
                mod = layers.viz_mod(o) if o.get('mx_style') else None
                if mod is not None:
                    mats += _layer_mats(o)
                mats += [sl.material for sl in o.material_slots if sl.material is not None]
                if not mats and any(m.type == 'NODES' for m in o.modifiers):
                    return True
                if any(materials.takes_light(m) for m in mats):
                    return True
        except Exception:
            return True
        return False
    return _kept('takes_light', make)


def _any_light():
    """v55: is there light for the air to show - a light that gives light, or a world that does?"""
    def make():
        try:
            sc = bpy.context.scene
            for o in sc.objects:
                if o.type == 'LIGHT' and not o.hide_render and _power(o):
                    return True
            w = sc.world
            for n in (w.node_tree.nodes if w is not None and w.node_tree else ()):
                if n.bl_idname != 'ShaderNodeBackground':
                    continue
                col, st = n.inputs[0], n.inputs[1]
                if (st.is_linked or float(st.default_value) > 1e-4) and (
                        col.is_linked or max(col.default_value[:3]) > 1e-4):
                    return True
        except Exception:
            return True
        return False
    return _kept('any_light', make)


def _haze():
    """v55: the rig's haze when it is there - (its material, does its scatter show, does its cloud glow) while an
    object in the scene wears it with some density, else None. Its colour is the colour of the light it scatters:
    with no light on it it shows none. (The material itself outlives the rig that made it.)"""
    hz = bpy.data.materials.get('MX_Rig_Haze')
    pv = hz.node_tree.nodes.get('MX Rig Haze') if hz is not None and hz.node_tree else None
    if pv is None:
        return None
    try:
        for o in bpy.data.objects:
            if o.type != 'MESH' or not o.users_collection or o.hide_render:
                continue
            if any(sl.material == hz for sl in o.material_slots):
                if float(o.get('base_density', 1.0)) <= 1e-6:
                    return None
                em = pv.inputs.get('Emission Strength')
                return hz, _any_light(), bool(em is not None and (em.is_linked or float(em.default_value) > 1e-6))
    except Exception:
        return hz, True, True
    return None


def _picture_node(scene=None):
    """The compositor's own hue and saturation (the Post panel's Saturation): what turns a whole picture."""
    tree = getattr(scene or bpy.context.scene, 'compositing_node_group', None)
    n = tree.nodes.get('MX Saturation') if tree is not None else None
    if n is None or n.inputs.get('Hue') is None or n.inputs.get('Saturation') is None:
        return None
    return n


def _wanted(sc):
    """What Preset Settings lists colours of, as the scene is now: [(kind, target, knob, label, group)] - every
    colour a visualizer's or a set piece's surface draws with, the lights that show, the air."""
    from .viz import surfaces
    names = tuple(COLOR_KNOBS) + tuple(n for n in getattr(surfaces, 'EXTRA_COLORS', ())
                                      if n[0] not in dict(COLOR_KNOBS))
    out, seen = [], set()

    def surface(mat, grp):
        for nm, lab in names:
            k_ = materials.knob(mat, nm)
            # (v43: a colour's name may be a number in another surface - 'MX Ring', 'MX Wire': skip those)
            if (mat.name, nm) in seen or k_ is None or not hasattr(k_.default_value, '__len__'):
                continue
            if not materials.knob_live(mat, nm):            # (v55: a colour this surface doesn't draw with)
                continue
            seen.add((mat.name, nm))
            out.append(('MAT', mat.name, nm, lab, grp))

    for o in layers.layer_objects():
        try:
            sleeve = layers.get_input(layers.viz_mod(o), 'Sleeve Material')
        except Exception:
            sleeve = None
        for mat in _layer_mats(o):
            surface(mat, o.name[3:] + (' Sleeve' if mat == sleeve else ''))   # (v43: a sleeve's colours by themselves)
    for o, mats in _set_pieces():                           # (v55: the set's pieces' colours)
        for mat in mats:
            surface(mat, 'Set: ' + _piece_name(o))
    if _takes_light():                                      # (v55: a light's colour shows on what takes light)
        for o in _lights():
            if _lit(o):
                out.append(('LIGHT', o.name, '', o.name.replace('MX_Rig_', '').replace('MX_', '').replace('_', ' '),
                            'Lights'))
    haze = _haze()                                          # (v55: only what shows of the air)
    if haze is not None:
        if haze[1]:
            out.append(('VOL', haze[0].name, 'MX Rig Haze|Color', 'Haze', 'Air'))
        if haze[2]:
            out.append(('VOL', haze[0].name, 'MX Rig Haze|Emission Color', 'Cloud Glow', 'Air'))
    return out


def _signature(scene):
    """What makes the list of colours another list altogether: the preset, the Look, the visualizers (adj.sig)."""
    return json.dumps([scene.get('mx_preset', ''), scene.get('mx_look', ''),
                       [o.name for o in layers.layer_objects()]])


def _soft(scene):
    """What the list holds as the scene is now (adj.sig2: a knob turned may bring a colour in or take one out)."""
    return _kept('soft', lambda: json.dumps([w[:3] for w in _wanted(scene)]))


def _fill(adj, wanted, keep=None):
    """The list rebuilt from what is wanted; keep = {(kind, target, knob): base} of the colours that stay (theirs is
    kept, a new one's is worked back from where the masters stand)."""
    adj.items.clear()
    for kind, target, knob, label, group in wanted:
        it = adj.items.add()
        it.kind, it.target, it.knob, it.label, it.group = kind, target, knob, label, group
        c = _get(it)
        if keep is not None and (kind, target, knob) in keep:
            it.base = keep[(kind, target, knob)]
        elif c is not None:
            it.base = unshift(c, adj.hue_on, adj.sat_on) if keep is not None and not adj.picture else c


def collect(scene=None):
    """Gather the scene's colours and glows as they are now: the base every turn of Hue / Saturation / Glow
    starts from (the masters back at 0 / 1 / 1)."""
    sc = scene or bpy.context.scene
    adj = getattr(sc, 'mixxer_adj', None)
    if adj is None:
        return 0
    _GUARD['on'] = True
    try:
        _KEEP.clear()
        materials.forget_reach()
        pn = _picture_node(sc)
        if adj.picture and pn is not None:                  # (a picture it turned goes back first: no preset sets
            try:                                            # the hue; the saturation only if it is still ours)
                pn.inputs['Hue'].default_value = 0.5
                ss = pn.inputs['Saturation']
                if abs(float(ss.default_value) - adj.pic_sat * adj.sat_on) < 1e-4:
                    ss.default_value = adj.pic_sat
            except Exception:
                pass
        adj.hue = adj.hue_on = 0.0
        adj.sat = adj.sat_on = 1.0
        adj.glow = adj.glow_on = 1.0
        fxp = bool(sc.get('mx_fxp'))
        wanted = [] if fxp else _wanted(sc)
        # (v55: no surface colour to turn - the colours are in a picture, a ramp, an FX Playlist design with no
        # palette: the masters turn the whole picture)
        quiet = quiet_ids(sc)
        if fxp:
            from .viz import fxplaylist
            adj.picture = pn is not None and not (fxplaylist.has_palette(sc) and not all(
                'F|pal|%s' % r in quiet for r, _l in fxplaylist.ROLES))
        else:
            # (a surface colour that shows: one in the list and not a quiet one. 'M|hue': the audit turned the
            # colours listed and the picture, which has colour, stayed as it was - Video Synth's colours are its
            # oscillators', its one swatch white)
            adj.picture = pn is not None and ('M|hue' in quiet or not any(
                w[0] == 'MAT' and 'C|%s|%s' % (w[4], w[3]) not in quiet for w in wanted))
        adj.pic_sat = float(pn.inputs['Saturation'].default_value) if pn is not None else 1.0
        _fill(adj, wanted)
        glows = {}
        if not fxp:
            for o in layers.layer_objects():
                for mat in _layer_mats(o):
                    g = materials.knob(mat, 'MX Glow')
                    if g is not None and materials.knob_live(mat, 'MX Glow'):
                        glows[mat.name] = float(g.default_value)
        adj.glows = json.dumps(glows)
        adj.sig, adj.sig2 = _signature(sc), json.dumps([w[:3] for w in wanted])
    finally:
        _GUARD['on'] = False
    return len(adj.items)


def sync(scene=None):
    """v55: the list brought up to the scene as it is now without touching the masters - a knob turned brought a
    colour in or took one out (the dashes' colour once there are dashes)."""
    sc = scene or bpy.context.scene
    adj = getattr(sc, 'mixxer_adj', None)
    if adj is None or sc.get('mx_fxp'):
        return 0
    _GUARD['on'] = True
    try:
        _KEEP.clear()
        materials.forget_reach()
        wanted = _wanted(sc)
        keep = {(it.kind, it.target, it.knob): tuple(it.base) for it in adj.items}
        _fill(adj, wanted, keep)
        adj.sig2 = json.dumps([w[:3] for w in wanted])
    finally:
        _GUARD['on'] = False
    return len(adj.items)


def _upd_master(self, context):
    if _GUARD['on']:
        return
    _GUARD['on'] = True
    try:
        if self.picture:                                    # (v55: the whole picture, on the compositor's node)
            pn = _picture_node(context.scene if context else None)
            if pn is not None:
                hs, ss = pn.inputs['Hue'], pn.inputs['Saturation']
                if self.sat_on > 1e-4 and abs(float(ss.default_value) - self.pic_sat * self.sat_on) > 1e-4:
                    self.pic_sat = float(ss.default_value) / self.sat_on      # (changed by hand: from there)
                hs.default_value = (0.5 + self.hue / 360.0) % 1.0
                ss.default_value = self.pic_sat * self.sat
        else:
            for it in self.items:
                cur = _get(it)
                if cur is None:
                    continue
                want = shift(it.base, self.hue_on, self.sat_on)
                if max(abs(a - b) for a, b in zip(cur, want)) > 2e-3:     # changed by hand: turn from there
                    it.base = unshift(cur, self.hue_on, self.sat_on)
                _set(it, shift(it.base, self.hue, self.sat))
        self.hue_on, self.sat_on = self.hue, self.sat
    finally:
        _GUARD['on'] = False


def _upd_glow(self, context):
    if _GUARD['on']:
        return
    _GUARD['on'] = True
    try:
        try:
            glows = json.loads(self.glows or '{}')
        except Exception:
            glows = {}
        for name, base in list(glows.items()):
            k = materials.knob(bpy.data.materials.get(name), 'MX Glow')
            if k is None:
                continue
            want = base * self.glow_on
            if abs(float(k.default_value) - want) > 1e-4 and self.glow_on > 1e-4:
                base = float(k.default_value) / self.glow_on
                glows[name] = base
            k.default_value = base * self.glow
        self.glows = json.dumps(glows)
        self.glow_on = self.glow
    finally:
        _GUARD['on'] = False


class MixxerAdjItem(PropertyGroup):
    kind: StringProperty()        # MAT: a surface's colour knob; LIGHT: a light's colour; VOL: a volume's colour
    target: StringProperty()
    knob: StringProperty()
    label: StringProperty()
    group: StringProperty()
    base: FloatVectorProperty(size=3)


class MixxerAdj(PropertyGroup):
    items: CollectionProperty(type=MixxerAdjItem)
    glows: StringProperty()
    sig: StringProperty()
    sig2: StringProperty()          # (v55: what the list held, to bring it up to date without resetting the masters)
    picture: BoolProperty()         # (v55: the masters turn the whole picture - no surface colour is a knob)
    pic_sat: FloatProperty(default=1.0)
    hue: FloatProperty(name='Hue', default=0.0, min=-180.0, max=180.0, update=_upd_master,
                       description='Turn every colour of the scene round the colour wheel together (degrees): the '
                                   'visualizers, the lights, the haze - each from where the preset put it')
    sat: FloatProperty(name='Saturation', default=1.0, min=0.0, max=2.0, update=_upd_master,
                       description='Every colour of the scene paler (under 1) or stronger (over 1), together')
    glow: FloatProperty(name='Glow', default=1.0, min=0.0, max=4.0, update=_upd_glow,
                        description='Every visualizer\'s glow, together (x what the preset gave each)')
    hue_on: FloatProperty(default=0.0)
    sat_on: FloatProperty(default=1.0)
    glow_on: FloatProperty(default=1.0)


class MIXXER_OT_adjust_reset(bpy.types.Operator):
    """Put the colours and the glow back as the preset made them"""
    bl_idname = 'mixxer.adjust_reset'
    bl_label = 'Reset Colours'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        adj = context.scene.mixxer_adj
        adj.hue, adj.sat, adj.glow = 0.0, 1.0, 1.0      # (a whole picture turned goes back with these)
        _GUARD['on'] = True
        try:
            for it in adj.items:
                _set(it, it.base)
        finally:
            _GUARD['on'] = False
        return {'FINISHED'}


class MIXXER_OT_adjust_refresh(bpy.types.Operator):
    """Gather the scene's colours again as they are now (the base Hue and Saturation turn from)"""
    bl_idname = 'mixxer.adjust_refresh'
    bl_label = 'Take These as the Base'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        collect(context.scene)
        return {'FINISHED'}


def _queue_collect(whole=True):
    """From a timer (a draw can't change the scene): the list gathered anew (whole: another preset, Look or
    visualizer under the panel), or only brought up to date (v55: a knob opened or shut a colour's branch)."""
    if _GUARD['queued']:
        return

    def run():
        _GUARD['queued'] = False
        try:
            (collect if whole else sync)(bpy.context.scene)
            for w in bpy.context.window_manager.windows:
                for a in w.screen.areas:
                    if a.type == 'PROPERTIES':
                        a.tag_redraw()
        except Exception as e:
            print('Mixxer preset settings:', e)
        return None
    _GUARD['queued'] = True
    bpy.app.timers.register(run, first_interval=0.05)


# ------------------------------------------------------------------------------------ the window
def _used(mod, it):
    """v55: does this input count for anything as the others are set? Blender's own answer (a turn's length counts
    for nothing with no corner to turn, a mode's settings while another mode is on), and GATES for the few it
    cannot see. An input a driver sets may switch others on and off as the song plays: a visualizer with any driven
    input counts all of its inputs as used."""
    try:
        o = mod.id_data
        key = ('driven', o.name, mod.name)
        if key not in _KEEP or time.monotonic() - _KEEP[key][0] > 2.0:
            ad = o.animation_data
            pre = 'modifiers["%s"]' % mod.name
            _KEEP[key] = (time.monotonic(), bool(ad and any(fc.data_path.startswith(pre) for fc in ad.drivers)))
        if _KEEP[key][1]:
            return True
        gate = GATES.get((mod.node_group.name, it.name))
        if gate is not None and abs(float(layers.get_input(mod, gate))) < 1e-9:
            return False
        return bool(mod.is_input_used(it.identifier))
    except Exception:
        return True


def _input(col, mod, name, text=None, hide_unused=False, rid=None, held=None, quiet=frozenset()):
    """A visualizer's input as a slider. One that counts for nothing as the others are set is greyed out, or left
    out (hide_unused: the Effects' list, which names only what the preset moves and shines by)."""
    try:
        it = layers.input_item(mod, name)
        slot = getattr(mod.properties.inputs, it.identifier)
    except Exception:
        return False
    used = _used(mod, it)
    if hide_unused and not used:
        return False
    return emit(col, rid or 'I|%s|%s' % (mod.id_data.name[3:], name), slot, 'value', text or name, grey=not used,
                held=held, quiet=quiet)


def _has_input(mod, name, used=False):
    try:
        it = layers.input_item(mod, name)
        if getattr(mod.properties.inputs, it.identifier, None) is None:
            return False
        return _used(mod, it) if used else True
    except Exception:
        return False


def _section(L, key, title, closed=False):
    hdr, body = L.panel('MIXXER_adj_' + ''.join(ch if ch.isalnum() else '_' for ch in key), default_closed=closed)
    hdr.label(text=title)
    return body


def quiet_ids(scene=None):
    """v55: the controls that changed nothing in this preset's picture when it was tested as it is built
    (adjust_quiet.QUIET, written by tests/tool_v55_quiet.py from the audit's renders: a colour of a part this preset
    doesn't have, a light on a surface that takes none, a glow on bolts that are hidden). They are drawn folded
    away, 'No effect in this preset', not left out: they may count once the preset is changed. Only while the
    preset's own visualizers are on - under another Look the list no longer describes the scene. Two of its names
    are the masters': 'M|glow' (the Glow over all changed nothing: folded with the rest) and 'M|hue' (Hue and
    Saturation found nothing to turn among the colours listed while the picture has colour: they turn the whole
    picture, see collect)."""
    sc = scene or bpy.context.scene
    try:
        from .adjust_quiet import QUIET
    except Exception:
        return frozenset()
    q = QUIET.get(sc.get('mx_preset', ''))
    if not q or list(q[0]) != [o.name for o in layers.layer_objects()]:
        return frozenset()
    return q[1]


def _put(L, data, prop, text, grey=False, slider=False):
    row = L.row(align=True)
    if grey:
        row.active = False
    row.prop(data, prop, text=text, slider=slider)


def emit(L, rid, data, prop, text=None, grey=False, slider=False, held=None, quiet=frozenset()):
    """A control drawn; or, one of the preset's quiet ones, kept for its section's fold (held). True when drawn."""
    q = rid in quiet
    if TRACE is not None:
        TRACE.append((rid, data, prop, q, bool(grey)))
    if q and held is not None:
        held.append((data, prop, text, grey, slider))
        return False
    _put(L, data, prop, text, grey, slider)
    return True


def fold(body, key, held):
    """The section's quiet controls, folded away under it."""
    if not held:
        return
    hdr, sub = body.panel('MIXXER_adj_quiet_' + key, default_closed=True)
    hdr.label(text='No effect in this preset (%d)' % len(held))
    if sub:
        col = sub.column(align=True)
        col.label(text='Changed nothing when it was tested as built', icon='INFO')
        for data, prop, text, grey, slider in held:
            _put(col, data, prop, text, grey, slider)


def _technique(L, objs):
    """v43: the knobs of the Fusion technique a blend is drawn with, for every layer material that has one. v44: and
    the Song Machines' surfaces' (surfaces_v44.TECH; v45: surfaces_v45.TECH; v46: surfaces_v46.TECH; v47:
    surfaces_v47.TECH; v48: surfaces_v48.TECH; v49: surfaces_v49.TECH; v50: surfaces_v50.TECH; v51:
    surfaces_v51.TECH; v52: surfaces_v52.TECH; v53: surfaces_v53.TECH; v54: surfaces_v54.TECH)."""
    from .viz import surfaces, surfaces_v43, surfaces_v44, surfaces_v45, surfaces_v46, surfaces_v47, surfaces_v48, \
        surfaces_v49, surfaces_v50, surfaces_v51, surfaces_v52, surfaces_v53, surfaces_v54
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    tech.update(surfaces_v45.TECH)
    tech.update(surfaces_v46.TECH)
    tech.update(surfaces_v47.TECH)
    tech.update(surfaces_v48.TECH)
    tech.update(surfaces_v49.TECH)
    tech.update(surfaces_v50.TECH)
    tech.update(surfaces_v51.TECH)
    tech.update(surfaces_v52.TECH)
    tech.update(surfaces_v53.TECH)
    tech.update(surfaces_v54.TECH)
    rows, seen = [], set()
    for o in objs:
        for mat in _layer_mats(o):
            kind = str(mat.get('mx_kind', ''))
            ks = [(nm, lab) for nm, lab in tech.get(kind, ()) if materials.knob(mat, nm) is not None and
                  materials.knob_live(mat, nm)]
            if ks and mat.name not in seen:
                seen.add(mat.name)
                rows.append((surfaces.LABEL.get(kind, kind), mat, ks, o.name[3:]))
    if not rows:
        return
    body = _section(L, 'technique', 'Its Technique')
    if not body:
        return
    quiet, held = quiet_ids(), []
    for lab, mat, ks, where in rows:
        col = body.column(align=True)
        # (two layers in one technique - Film Wisp's fibres and core: each by its layer's name)
        col.label(text=lab if len(rows) == 1 else '%s: %s' % (lab, where), icon='SHADING_TEXTURE')
        for nm, txt in ks:
            emit(col, 'T|%s|%s' % (where, nm), materials.knob(mat, nm), 'default_value', txt, held=held, quiet=quiet)
    fold(body, 'technique', held)


def _shape_motion(L, objs):
    """v55: every visualizer's own inputs - its shape, its motion, its light, what it listens to - under its
    group's own panels, as the Visualizers panel's Shape & Motion shows them; closed until wanted. With it a preset of
    any kind can be reshaped from its own window."""
    from . import ui
    vis = [(o, layers.viz_mod(o)) for o in objs]
    vis = [(o, m) for o, m in vis if m is not None and m.node_group is not None]
    for o, m in vis:
        title = 'Shape & Motion' if len(vis) == 1 else 'Shape & Motion: %s' % o.name[3:]
        body = _section(L, 'viz_' + o.name, title, closed=True)
        if body:
            ui.draw_modifier_inputs(body, m)


def stage_knobs():
    """v55: the stage's own knobs that count - the Environment's and the rig's (the Environment panel's sliders):
    [(the control object, key, label)]. A light's power is left out while nothing in the scene takes light."""
    from .viz import envs
    c = envs.ctrl()
    out = []
    if c is None:
        return out
    try:
        keys = [k for k in (c.get('mx_knobs') or []) if k in c.keys()]
    except Exception:
        keys = []
    for k in ('haze_density', 'cam_lights', 'key_light'):           # (older scenes: before mx_knobs named them)
        if k in c.keys() and k not in keys:
            keys.append(k)
    lit = None
    for k in keys:
        if k in LIGHT_KNOBS or k.endswith(LIGHT_ENDS):
            if lit is None:
                lit = _takes_light()
            if not lit:
                continue
        out.append((c, k, STAGE_LABELS.get(k) or k.replace('_', ' ').capitalize()))
    return out


def _all_grey(adj):
    """v55: is every colour listed a grey (4D Julia's black and white bands)? Hue and Saturation have nothing to turn
    then, until one of them is given a colour."""
    def make():
        n = 0
        for it in adj.items:
            c = _get(it)
            if c is None:
                continue
            d = [min(1.0, _srgb(x)) for x in c]
            if max(d) - min(d) > 0.03 * max(max(d), 1e-6):
                return False
            n += 1
        return n > 0
    return _kept('all_grey', make)


def draw_masters(body, adj, glow=True):
    """Hue, Saturation and Glow, and what they turn when no surface colour is a knob: the whole picture."""
    col = body.column(align=True)
    if adj.picture:
        col.label(text='Its colours are part of its picture:', icon='IMAGE_RGB')
        col.label(text='Hue and Saturation turn the whole picture')
    elif _all_grey(adj):                        # (the audit: 4D Julia's Hue and Saturation changed nothing)
        col.label(text='Its colours are greys: give one a colour', icon='INFO')
        col.label(text='below, and Hue and Saturation turn it')
    col.prop(adj, 'hue', slider=True)
    col.prop(adj, 'sat', slider=True)
    if glow:
        col.prop(adj, 'glow', slider=True)
    row = body.row(align=True)
    row.operator('mixxer.adjust_reset', icon='LOOP_BACK')
    if not adj.picture:
        row.operator('mixxer.adjust_refresh', text='', icon='FILE_REFRESH')


def draw(L, context):
    sc = context.scene
    if sc.get('mx_fxp'):                       # (v39: an FX Playlist preset: its colours and its own controls)
        try:
            from .viz import fxplaylist
            fxplaylist.draw_settings(L, context)
        except Exception as e:
            L.label(text='FX Playlist settings: %s' % e, icon='ERROR')
        return
    adj = getattr(sc, 'mixxer_adj', None)
    objs = layers.layer_objects()
    from . import defaults, kinds
    key = sc.get('mx_preset', '')
    # (v55: a preset that is all set and no visualizer - Cable Throat - has its settings here like any other)
    if adj is None or (not objs and key not in defaults.PRESETS):
        L.label(text='Put on a preset or a Look to adjust it', icon='INFO')
        return
    if adj.sig != _signature(sc):
        _queue_collect()
    elif adj.sig2 != _soft(sc):
        _queue_collect(whole=False)
    if key in defaults.PRESETS:
        lab, artist = defaults.PRESETS[key][0], defaults.PRESETS[key][1]
        L.label(text='%s  ·  %s  ·  %s' % (lab, kinds.LABEL.get(kinds.preset_kind(key), ''), artist), icon='PRESET')
    if sc.get('mx_fuse'):                      # (v42: a Fusion Mix - its Fusion's world, colours and light)
        try:
            from .viz import fxp_fuse
            fxp_fuse.draw_settings(_section(L, 'fusion', 'Its Fusion'), context)
        except Exception as e:
            L.label(text='Fusion settings: %s' % e, icon='ERROR')
    # ---- v43: a Fusion Blend - the knobs of the technique it is drawn with (surfaces_v43.TECH)
    _technique(L, objs)
    quiet = quiet_ids(sc)
    # ---- colour: the masters, then every colour by what it belongs to
    body = _section(L, 'colour', 'Colour')
    if body:
        try:
            has_glow = bool(json.loads(adj.glows or '{}'))
        except Exception:
            has_glow = True
        # (v55: a Glow that showed nothing in this preset - the storm's light is its lightning's, the greebles' the
        # stage's - waits in the fold with the other quiet ones)
        glow_q = has_glow and 'M|glow' in quiet
        draw_masters(body, adj, glow=has_glow and not glow_q)
        groups = []
        for it in adj.items:
            if it.group not in groups:
                groups.append(it.group)
        held = []
        if glow_q:
            emit(None, 'M|glow', adj, 'glow', 'Glow', slider=True, held=held, quiet=quiet)
        for g in groups:
            have = [it for it in adj.items if it.group == g and _slot(it)]
            show = []
            for it in have:                     # (v55: the quiet ones go to the fold, named with what they belong to)
                rid = 'C|%s|%s' % (it.group, it.label)
                if rid in quiet:
                    s = _slot(it)
                    emit(None, rid, s[0], s[1], '%s: %s' % (g, it.label), held=held, quiet=quiet)
                else:
                    show.append((rid, it))
            if not show:
                continue
            body.label(text=g)
            for i in range(0, len(show), 3):
                row = body.row(align=True)
                for rid, it in show[i:i + 3]:
                    c = row.column(align=True)
                    c.label(text=it.label)
                    s = _slot(it)
                    if TRACE is not None:
                        TRACE.append((rid, s[0], s[1], False, False))
                    c.prop(s[0], s[1], text='')
        fold(body, 'colour', held)
    # ---- effects: what makes it move and shine
    body = _section(L, 'effects', 'Effects')
    if body:
        held = []
        for o in objs:
            m = layers.viz_mod(o)
            if m is None:
                continue
            # (v55: only what counts - of the visualizer's inputs the ones it uses as it is set, of the surface's
            # knobs the ones it draws with; a visualizer with none of these is left out, all of its own inputs
            # are under Shape & Motion)
            ins = [nm for nm in MOTION + HITS if _has_input(m, nm, used=True)]
            knobs = [(materials.knob(mat, nm), lab) for mat in _layer_mats(o)[:1] for nm, lab in SURF
                     if materials.knob(mat, nm) is not None and materials.knob_live(mat, nm)]
            if not ins and not knobs:
                continue
            # (a visualizer all of whose rows are quiet here keeps no heading of its own)
            ids = ['E|%s|in:%s' % (o.name[3:], nm) for nm in ins] + ['E|%s|k:%s' % (o.name[3:], lab)
                                                                      for _k, lab in knobs]
            col = body.column(align=True)
            if not all(i in quiet for i in ids):
                col.label(text=o.name[3:], icon='GEOMETRY_NODES')
            for nm in ins:
                _input(col, m, nm, rid='E|%s|in:%s' % (o.name[3:], nm), held=held, quiet=quiet)
            for k, lab in knobs:
                emit(col, 'E|%s|k:%s' % (o.name[3:], lab), k, 'default_value', lab, held=held, quiet=quiet)
        # (v55: every knob of the stage - the Environment's and the rig's - where there were three of them)
        col = body.column(align=True)
        col.label(text='Stage & Lens', icon='OUTLINER_OB_VOLUME')
        for c, k, lab in stage_knobs():
            emit(col, 'S|%s' % k, c, '["%s"]' % k, lab, slider=True, held=held, quiet=quiet)
        tree = getattr(sc, 'compositing_node_group', None)
        bl = tree.nodes.get('MX Bloom') if tree is not None else None
        if bl is not None and bl.inputs.get('Strength') is not None:
            # (v55: with where it starts - in a dark picture nothing is bright enough to bloom until this comes down)
            emit(col, 'S|bloom', bl.inputs['Strength'], 'default_value', 'Bloom')
            if bl.inputs.get('Threshold') is not None:
                emit(col, 'S|bloom_from', bl.inputs['Threshold'], 'default_value', 'Bloom From')
        cc = bpy.data.objects.get('MX_CamCtrl')
        if cc is not None and 'lens' in cc.keys():
            emit(col, 'S|lens', cc, '["lens"]', 'Lens (mm)', held=held, quiet=quiet)
        fold(body, 'effects', held)
    # ---- shape: the customizer of the kinds whose shape is the point
    for o in objs:
        m = layers.viz_mod(o)
        if m is None or m.node_group is None:
            continue
        spec = SHAPE.get(m.node_group.name)
        if not spec:
            continue
        body = _section(L, 'shape_' + o.name, '%s: %s' % (spec[0], o.name[3:]), closed=False)
        if body:
            col = body.column(align=True)
            held = []
            for nm in spec[1]:
                _input(col, m, nm, rid='H|%s|%s' % (o.name[3:], nm), held=held, quiet=quiet)
            fold(body, 'shape_' + ''.join(ch if ch.isalnum() else '_' for ch in o.name), held)
    _shape_motion(L, objs)


class MIXXER_OT_fxp_palette(bpy.types.Operator):
    """Paint the FX Playlist preset with this set of four colours (Its Own: the colours it was made with)"""
    bl_idname = 'mixxer.fxp_palette'
    bl_label = 'FX Playlist Colours'
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty()

    def execute(self, context):
        from .viz import fxplaylist
        return {'FINISHED'} if fxplaylist.set_palette(context.scene, self.name) else {'CANCELLED'}


class MIXXER_OT_fxp_sim_bake(bpy.types.Operator):
    """Bake this simulation preset's shot again (it is kept in Mixxer's folder for every song; it starts again on
    the bar lines)"""
    bl_idname = 'mixxer.fxp_sim_bake'
    bl_label = 'Bake the Simulation Again'
    bl_options = {'REGISTER'}

    def execute(self, context):
        from .viz import fxp_sims
        key = fxp_sims.current(context.scene)
        if not key or fxp_sims.baking(key):
            return {'CANCELLED'}
        fxp_sims.bake(key, context.scene)
        return {'FINISHED'}


CLASSES = [MixxerAdjItem, MixxerAdj, MIXXER_OT_adjust_reset, MIXXER_OT_adjust_refresh, MIXXER_OT_fxp_palette,
           MIXXER_OT_fxp_sim_bake]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_adj = PointerProperty(type=MixxerAdj)


def unregister():
    try:
        del bpy.types.Scene.mixxer_adj
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
