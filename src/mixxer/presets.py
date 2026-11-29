"""My Looks: save the whole look of the visuals as a preset and put it on any song later.

A preset is a JSON file in ~/Music/Mixxer/Presets. It holds everything that makes the look and nothing about the
song: every visualizer layer (type, sliders, colours, glow, placement, audio reactions, labels), the accent colour,
the environment and its knobs, fog / floor / lights / reflections, the post grade, exposure and kick flash, the
camera rig and the reactivity gains. Applying one rebuilds the layers and settings on the current song.
"""
import json
import os
import re
import time

import bpy
from bpy.props import StringProperty

from . import paths
from .viz import envs, layers, materials, modulate, scene as stage

PRESET_DIR = os.path.join(paths.DEFAULT_CACHE, 'Presets')
VERSION = 1
MAT_VALUES = ('MX Glow', 'MX Base Glow', 'MX Gamma', 'MX Age Fade', 'MX Roughness',
              'MX Smoke Density', 'MX CO2 Glow', 'MX Accent Tint',                    # (these three: Pyro)
              'MX Pattern', 'MX Edge', 'MX Film', 'MX Flicker', 'MX Scanlines', 'MX Alpha',   # (the surfaces')
              'MX Dots', 'MX Ink')                                                    # (v26: Halftone's)
MAT_COLORS = ('MX Accent', 'MX Hot', 'MX Metal', 'MX Fire', 'MX Fire Core', 'MX Smoke', 'MX CO2',
              'MX Chrome', 'MX Tone Low', 'MX Tone Mid', 'MX Tone High')
LIGHTS = ('L_Key_Top', 'L_Rim_Accent_L', 'L_Rim_Accent_R', 'L_Strobe', 'L_Kicker_Cool')
POST = ('MX Bloom', 'MX Dispersion', 'MX Vignette', 'MX Grain', 'MX Saturation')
SKIP_SOCKETS = {'NodeSocketObject', 'NodeSocketMaterial', 'NodeSocketGeometry', 'NodeSocketCollection',
                'NodeSocketImage', 'NodeSocketTexture'}


def _plain(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    if isinstance(v, bpy.types.ID):
        return None
    try:
        return [float(x) for x in v]
    except TypeError:
        return str(v)


# ------------------------------------------------------------------------------------ capture
def _capture_layer(o):
    m = layers.viz_mod(o)
    if m is None or m.node_group is None:
        return None
    recs = modulate.mods(o)
    base = {r['target']: o.get('mxm_%s_b' % r['id']) for r in recs}
    ins, objs = {}, {}
    for it in layers._iface_inputs(m.node_group):
        if it.socket_type == 'NodeSocketObject' and it.name not in modulate.DATA_INPUTS:
            try:                                    # a logo's curve, the pyro's emitter object: kept by name
                ob = layers.get_input(m, it.name)
            except Exception:
                ob = None
            if ob is not None:
                objs[it.name] = ob.name
            continue
        if it.socket_type in SKIP_SOCKETS or it.name in modulate.DATA_INPUTS:
            continue
        try:
            v = layers.get_input(m, it.name)
        except Exception:
            continue
        b = base.get('input:' + it.name)
        ins[it.name] = _plain(b if b is not None else v)
    mat_vals, mat_cols = {}, {}
    try:
        mat = layers.get_input(m, 'Material')
    except Exception:
        mat = None
    if mat is not None:
        from .viz import surfaces             # (and every surface's own knobs: the v27 ones register there)
        # (a knob is kept by its kind: a number or a colour, whatever list its name is in)
        for nm in MAT_VALUES + tuple(n for n, _l in surfaces.EXTRA_VALUES if n not in MAT_VALUES):
            k = materials.knob(mat, nm)
            if k is not None and not hasattr(k.default_value, '__len__'):
                b = base.get('mat:' + nm)
                mat_vals[nm] = float(b if b is not None else k.default_value)
        for nm in MAT_COLORS + tuple(n for n, _l in surfaces.EXTRA_COLORS if n not in MAT_COLORS):
            k = materials.knob(mat, nm)
            if k is not None and hasattr(k.default_value, '__len__'):
                mat_cols[nm] = [float(x) for x in k.default_value]
    sc = list(o.scale)
    rot = list(o.rotation_euler)
    loc = list(o.location)
    if base.get('obj:scale') is not None:
        sc = [float(base['obj:scale'])] * 3
    if base.get('obj:rot_z') is not None:
        rot[2] = float(base['obj:rot_z'])
    if base.get('obj:loc_z') is not None:
        loc[2] = float(base['obj:loc_z'])
    labels = []
    for ch in o.children:
        if ch.name.startswith('MX_Label_') and ch.type == 'FONT':
            labels.append({'text': ch.data.body, 'x': ch.location.x, 'z': ch.location.z, 'size': ch.scale.x})
    from .viz import surfaces
    return {'style': o['mx_style'], 'name': o.name[3:].split('.')[0], 'inputs': ins, 'objects': objs,
            'surface': surfaces.kind_of(mat) if mat is not None else 'METAL', 'mat': mat_vals, 'colors': mat_cols, 'loc': [float(x) for x in loc], 'rot': [float(x) for x in rot],
            'scale': [float(x) for x in sc], 'hide_viewport': bool(o.hide_viewport),
            'hide_render': bool(o.hide_render), 'show_viewport': bool(m.show_viewport),
            'cast_shadow': bool(getattr(o, 'visible_shadow', True)),
            'mods': [{'target': r['target'], 'ch': r['ch'], 'amount': float(o.get('mxm_%s_a' % r['id'], 0.0))}
                     for r in recs], 'labels': labels, 'stack': _capture_stack(o, m)}


def _capture_stack(o, vm):
    """Balls and the Visualizer Effects stacked after the visualizer, in their order, with their knobs."""
    out, after = [], False
    for m in o.modifiers:
        if m == vm:
            after = True
            continue
        if not after or m.type != 'NODES' or m.node_group is None or not m.node_group.name.startswith('MX '):
            continue
        ins = {}
        for it in layers._iface_inputs(m.node_group):
            if it.socket_type in SKIP_SOCKETS or it.name in modulate.DATA_INPUTS:
                continue
            try:
                ins[it.name] = _plain(layers.get_input(m, it.name))
            except Exception:
                pass
        out.append({'group': m.node_group.name, 'name': m.name, 'inputs': ins,
                    'show_viewport': bool(m.show_viewport), 'show_render': bool(m.show_render)})
    return out


def capture(scene):
    d = {'version': VERSION, 'saved': time.strftime('%Y-%m-%d %H:%M'), 'base_look': scene.get('mx_look', ''),
         'palette': scene.get('mx_palette', 'BLOOD'), 'accent_custom': [float(x) for x in scene.mixxer.accent_custom],
         'layers': [x for x in (_capture_layer(o) for o in layers.layer_objects()) if x]}
    c = envs.ctrl()
    d['env'] = scene.get('mx_env', 'VOID')
    if scene.get('mx_rig'):                     # v27: a preset's own light (its artist's rig, the house stage off)
        d['rig'] = scene['mx_rig']
        try:
            d['rig_opts'] = json.loads(scene.get('mx_rig_opts', '{}'))
        except Exception:
            d['rig_opts'] = {}
    d['env_knobs'] = {k: float(c[k]) for k in c.get('mx_knobs', [])} if c is not None else {}
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        d['fog'] = {'density': float(fog.get('base_density', 0.018)), 'react': float(fog.get('react', 0.6)),
                    'off': bool(fog.hide_render)}
    floor = bpy.data.objects.get('MX_Floor')
    if floor is not None:
        d['floor'] = {'hidden': bool(floor.hide_render), 'z': float(floor.location.z)}
        fm = bpy.data.materials.get('MX_Floor_Wet')
        if fm and fm.node_tree.nodes.get('MX Wetness'):
            d['floor']['wetness'] = float(fm.node_tree.nodes['MX Wetness'].outputs[0].default_value)
    d['lights'] = {}
    for n in LIGHTS:
        o = bpy.data.objects.get(n)
        if o is not None:
            d['lights'][n] = {k: float(o[k]) for k in ('base_W', 'react', 'rest') if k in o.keys()}
    w = scene.world
    if w and w.node_tree and w.node_tree.nodes.get('MX Reflections'):
        d['reflections'] = float(w.node_tree.nodes['MX Reflections'].inputs['Strength'].default_value)
    d['post'] = {}
    for nm in POST:
        k = stage.post_knob(nm)
        if k is not None:
            d['post'][nm] = float(k.default_value)
    d['exposure'] = float(scene.get('mx_exposure', scene.view_settings.exposure))
    d['flash'] = float(scene.get('mx_flash', 0.0))
    d['view_look'] = scene.view_settings.look
    cam = bpy.data.objects.get('MX_CamCtrl')
    if cam is not None:
        d['camera'] = {k: float(cam[k]) for k in cam.keys() if isinstance(cam[k], (int, float)) and
                       k != 'orbit_phase'}
        if d['camera'].get('mode') == 4:           # the orbit that follows the song: saved as its preset below
            d['camera']['mode'] = 0.0
    d['cam_mode'] = scene.mixxer.cam_mode
    ob = getattr(scene, 'mixxer_orbit', None)
    if ob is not None:
        d['orbit'] = {k: getattr(ob, k) for k in ('preset', 'drop_bars', 'main_bars', 'calm_bars', 'ramp_beats',
                                                  'front_on_drop')}
    co = bpy.data.objects.get('CAM_Mixxer')
    if co is not None:
        d['dof'] = {'use': bool(co.data.dof.use_dof), 'fstop': float(co.data.dof.aperture_fstop)}
    ac = bpy.data.objects.get('AUDIO_CTRL')
    if ac is not None:
        d['gains'] = {k[:-5]: float(ac[k]) for k in ac.keys() if k.endswith('_gain')}
    return d


# ------------------------------------------------------------------------------------ apply
def _song_stems():
    wv = bpy.data.objects.get('MX_DATA_Wave')
    if wv is None or wv.data is None:
        return set()
    return {a.name[5:] for a in wv.data.attributes if a.name.startswith('wave_')}


def _safe_source(style, v, stems):
    if not isinstance(v, str):
        return v
    low = v.lower()
    if low.startswith('mix') or not stems:
        return v
    if low in stems:
        return v
    return 'Mix (stereo)' if style == 'XY' else 'Mix'


def _apply_layer(L, stems):
    st = L.get('style', 'SCOPE')
    if st not in layers.STYLES:
        return None
    o = layers.add_layer(st, L.get('name') or None, loc=tuple(L.get('loc', (0, 0, 0))),
                         rot=tuple(L.get('rot', (0, 0, 0))), surface=L.get('surface'))
    o.scale = tuple(L.get('scale', (1, 1, 1)))
    m = layers.viz_mod(o)
    for k, v in (L.get('inputs') or {}).items():
        if k == 'Source':
            v = _safe_source(st, v, stems)
        try:
            layers.set_input(m, k, v)
        except Exception as e:
            print('Mixxer preset: %s.%s = %r: %s' % (o.name, k, v, e))
    for k, nm in (L.get('objects') or {}).items():     # the same logo / emitter, when this file has it
        ob = bpy.data.objects.get(nm)
        if ob is not None:
            try:
                layers.set_input(m, k, ob)
            except Exception as e:
                print('Mixxer preset: %s.%s = %r: %s' % (o.name, k, nm, e))
    mat = layers.get_input(m, 'Material')
    if mat is not None:
        for nm, v in (L.get('mat') or {}).items():
            k = materials.knob(mat, nm)
            if k is not None and not hasattr(k.default_value, '__len__'):
                k.default_value = v
        for nm, v in (L.get('colors') or {}).items():
            k = materials.knob(mat, nm)
            if k is not None and hasattr(k.default_value, '__len__'):
                k.default_value = tuple(v)
    o.hide_viewport = bool(L.get('hide_viewport', False))
    o.hide_render = bool(L.get('hide_render', False))
    o.visible_shadow = bool(L.get('cast_shadow', True))     # (v28: Core Bloom's core casts none)
    m.show_viewport = bool(L.get('show_viewport', True))
    have = set(modulate.channel_items())
    for r in L.get('mods') or []:
        if r.get('ch') not in have:
            continue
        try:
            modulate.add(o, r['target'], r['ch'], amount=float(r.get('amount', 0.0)))
        except Exception as e:
            print('Mixxer preset: reaction %r: %s' % (r, e))
    for lab in L.get('labels') or []:
        try:
            layers._label(lab['text'], o, lab.get('x', -5.5), lab.get('z', 0.0), lab.get('size', 0.32))
        except Exception as e:
            print('Mixxer preset: label', e)
    _apply_stack(o, L.get('stack'))
    o.update_tag()
    return o


def _apply_stack(o, stack):
    """Balls and the Visualizer Effects again, in their order (a My Look saved before them has none)."""
    from .viz import balls, effects
    for S in stack or []:
        grp, m = S.get('group', ''), None
        try:
            if grp == balls.MOD:
                balls.set_balls(o, True)
                m = balls.balls_mod(o)
            elif effects.key_of_group(grp):
                m = effects.add(o, effects.key_of_group(grp))
        except Exception as e:
            print('Mixxer preset: %s on %s: %s' % (grp, o.name, e))
        if m is None:
            continue
        for k, v in (S.get('inputs') or {}).items():
            try:
                layers.set_input(m, k, v)
            except Exception as e:
                print('Mixxer preset: %s.%s = %r: %s' % (m.name, k, v, e))
        m.show_viewport = bool(S.get('show_viewport', True))
        m.show_render = bool(S.get('show_render', True))


def apply(scene, d, context=None):
    """Rebuild the look `d` (from capture / a preset file) on the current song."""
    from . import props
    context = context or bpy.context
    if bpy.data.objects.get('CAM_Mixxer') is None:
        stage.build_stage(d.get('palette', 'BLOOD'), scene.render.fps)
    pal = d.get('palette', 'BLOOD')
    if pal == 'CUSTOM' and d.get('accent_custom'):
        scene.mixxer.accent_custom = tuple(d['accent_custom'])
    try:
        envs.apply_env(d.get('env', 'VOID'))
    except Exception as e:
        print('Mixxer preset: environment', e)
    c = envs.ctrl()
    if c is not None:
        for k, v in (d.get('env_knobs') or {}).items():
            if k in c.keys():
                c[k] = v
        c.update_tag()
    layers.clear_layers()
    stems = _song_stems()
    made = []
    for L in d.get('layers') or []:
        try:
            o = _apply_layer(L, stems)
            if o is not None:
                made.append((o, L))
        except Exception as e:
            print('Mixxer preset: layer', L.get('name'), e)
    valid = {i.identifier for i in scene.mixxer.bl_rna.properties['palette'].enum_items}
    if pal in valid:
        if scene.mixxer.palette != pal:
            scene.mixxer.palette = pal          # its update re-tints layers, lights and the environment
        else:
            props.apply_palette(context, pal)
    for o, L in made:                           # then the colours each layer was saved with
        m = layers.viz_mod(o)
        mat = layers.get_input(m, 'Material') if m else None
        if mat is not None:
            for nm, v in (L.get('colors') or {}).items():
                k = materials.knob(mat, nm)
                if k is not None and hasattr(k.default_value, '__len__'):
                    k.default_value = tuple(v)
    if d.get('rig'):                            # v27: the artist's own light, over the set and the visualizers
        from .viz import rigs
        try:
            rigs.apply(d['rig'], d.get('rig_opts') or None)
            c = envs.ctrl()
            for k, v in (d.get('env_knobs') or {}).items():
                if c is not None and k in c.get('mx_rig_knobs', []):
                    c[k] = v
            if c is not None:
                c.update_tag()
        except Exception as e:
            print('Mixxer preset: rig', e)
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None and d.get('fog'):
        f = d['fog']
        fog['base_density'] = f.get('density', fog.get('base_density', 0.018))
        fog['react'] = f.get('react', fog.get('react', 0.6))
        fog.hide_render = fog.hide_viewport = bool(f.get('off', False))
        fog.update_tag()
    floor = bpy.data.objects.get('MX_Floor')
    if floor is not None and d.get('floor'):
        f = d['floor']
        floor.hide_render = floor.hide_viewport = bool(f.get('hidden', False))
        floor.location.z = f.get('z', floor.location.z)
        fm = bpy.data.materials.get('MX_Floor_Wet')
        if 'wetness' in f and fm and fm.node_tree.nodes.get('MX Wetness'):
            fm.node_tree.nodes['MX Wetness'].outputs[0].default_value = f['wetness']
    for n, vals in (d.get('lights') or {}).items():
        o = bpy.data.objects.get(n)
        if o is not None:
            for k, v in vals.items():
                o[k] = v
            o.update_tag()
    w = scene.world
    if 'reflections' in d and w and w.node_tree and w.node_tree.nodes.get('MX Reflections'):
        w.node_tree.nodes['MX Reflections'].inputs['Strength'].default_value = d['reflections']
    for nm, v in (d.get('post') or {}).items():
        k = stage.post_knob(nm)
        if k is not None:
            k.default_value = v
    if 'mx_exposure' in scene.keys() and 'exposure' in d:
        scene['mx_exposure'] = d['exposure']
    if 'mx_flash' in scene.keys() and 'flash' in d:
        scene['mx_flash'] = d['flash']
    try:
        scene.view_settings.look = d.get('view_look', scene.view_settings.look)
    except Exception:
        pass
    cam = bpy.data.objects.get('MX_CamCtrl')
    if cam is not None and d.get('camera'):
        for k, v in d['camera'].items():
            if k in cam.keys():
                cam[k] = v
        cam.update_tag()
        if 'mx_cam_before' in scene.keys():
            del scene['mx_cam_before']      # the saved framing is the one to keep
    try:
        if d.get('cam_mode') is not None:
            scene.mixxer.cam_mode = d['cam_mode']
    except Exception:
        pass
    ob = getattr(scene, 'mixxer_orbit', None)
    if ob is not None and d.get('orbit'):
        try:
            from . import orbits
            c = orbits.ctrl()
            if c is not None and orbits.SAVED in c.keys():
                del c[orbits.SAVED]            # the look's framing just applied is the one to come back to
            for k, v in d['orbit'].items():
                if k != 'preset':
                    setattr(ob, k, v)
            ob.preset = d['orbit'].get('preset', 'LOOK')     # applies it
        except Exception as e:
            print('Mixxer preset: orbit', e)
    co = bpy.data.objects.get('CAM_Mixxer')
    if co is not None and d.get('dof'):
        co.data.dof.use_dof = d['dof'].get('use', False)
        co.data.dof.aperture_fstop = d['dof'].get('fstop', 2.8)
    ac = bpy.data.objects.get('AUDIO_CTRL')
    if ac is not None:
        for k, v in (d.get('gains') or {}).items():
            if k + '_gain' in ac.keys():
                ac[k + '_gain'] = v
        ac.update_tag()
    scene['mx_look'] = 'PRESET'
    for o in layers.layer_objects():
        o.update_tag()
    return True


# ------------------------------------------------------------------------------------ files
def _fname(name):
    s = re.sub(r'[^A-Za-z0-9 _\-\(\)]+', '', name).strip()[:60] or 'Look'
    return os.path.join(PRESET_DIR, s + '.json')


_CACHE = {'mtime': None, 'list': []}


def list_presets():
    """[(name, path)] sorted by name; re-read only when the folder changes."""
    try:
        mt = os.stat(PRESET_DIR).st_mtime
    except OSError:
        return []
    if _CACHE['mtime'] != mt:
        out = []
        for fn in sorted(os.listdir(PRESET_DIR), key=str.lower):
            if fn.lower().endswith('.json'):
                out.append((fn[:-5], os.path.join(PRESET_DIR, fn)))
        _CACHE.update(mtime=mt, list=out)
    return _CACHE['list']


def save(scene, name):
    os.makedirs(PRESET_DIR, exist_ok=True)
    d = capture(scene)
    d['name'] = name
    p = _fname(name)
    tmp = p + '.part'
    with open(tmp, 'w') as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, p)
    _CACHE['mtime'] = None
    return p


def load(name_or_path):
    p = name_or_path if os.path.isfile(name_or_path) else _fname(name_or_path)
    with open(p) as f:
        return json.load(f)


# ------------------------------------------------------------------------------------ operators
class MIXXER_OT_preset_save(bpy.types.Operator):
    """Save the current look (visualizers, sliders, reactions, colours, environment, light, post, camera) as one
    of My Looks"""
    bl_idname = 'mixxer.preset_save'
    bl_label = 'Save Look'

    name: StringProperty(name='Name', default='My Look')
    overwrite: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        if self.overwrite and self.name:
            return context.window_manager.invoke_confirm(self, event, title='Update "%s"?' % self.name,
                                                         message='Replace it with the current look',
                                                         confirm_text='Update')
        base = context.scene.get('mx_look', '')
        label = layers.LOOKS.get(base, (None,))[0] if base in layers.LOOKS else 'My Look'
        names = {n for n, _ in list_presets()}
        nm, i = label, 2
        while nm in names:
            nm, i = '%s %d' % (label, i), i + 1
        self.name = nm
        return context.window_manager.invoke_props_dialog(self, width=320, title='Save Look', confirm_text='Save')

    def draw(self, context):
        self.layout.prop(self, 'name')
        if os.path.exists(_fname(self.name)):
            self.layout.label(text='Replaces the saved look with this name', icon='ERROR')

    def execute(self, context):
        if not self.name.strip():
            return {'CANCELLED'}
        if not layers.layer_objects():
            self.report({'WARNING'}, 'No visualizers to save')
            return {'CANCELLED'}
        p = save(context.scene, self.name.strip())
        context.scene.mixxer.status = 'Saved look "%s"' % os.path.basename(p)[:-5]
        return {'FINISHED'}


class MIXXER_OT_preset_apply(bpy.types.Operator):
    """Put this saved look on the current song"""
    bl_idname = 'mixxer.preset_apply'
    bl_label = 'Apply Look'
    bl_options = {'REGISTER', 'UNDO'}

    name: StringProperty()

    @classmethod
    def description(cls, context, props):
        try:
            d = load(props.name)
            parts = ['%d visualizer%s' % (len(d.get('layers', [])), '' if len(d.get('layers', [])) == 1 else 's')]
            env = envs.ENVS.get(d.get('env', ''), (d.get('env', ''),))[0]
            parts.append(env)
            return 'Apply "%s": %s (saved %s)' % (props.name, ', '.join(parts), d.get('saved', ''))
        except Exception:
            return 'Apply this saved look'

    def execute(self, context):
        try:
            d = load(self.name)
        except Exception as e:
            self.report({'ERROR'}, 'Could not read the look: %s' % e)
            return {'CANCELLED'}
        apply(context.scene, d, context)
        context.scene['mx_preset'] = self.name
        context.scene.mixxer.status = 'Look "%s" applied' % self.name
        return {'FINISHED'}


class MIXXER_OT_preset_delete(bpy.types.Operator):
    """Delete this saved look (moves the file to the Trash)"""
    bl_idname = 'mixxer.preset_delete'
    bl_label = 'Delete Look'

    name: StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event, title='Delete "%s"?' % self.name,
                                                     message='The saved look goes to the Trash',
                                                     confirm_text='Delete')

    def execute(self, context):
        p = _fname(self.name)
        if not os.path.exists(p):
            return {'CANCELLED'}
        trash = os.path.expanduser('~/.Trash')
        try:
            if os.path.isdir(trash):
                dst = os.path.join(trash, os.path.basename(p))
                if os.path.exists(dst):
                    dst = dst[:-5] + ' %s.json' % time.strftime('%H%M%S')
                os.replace(p, dst)
            else:
                os.remove(p)
        except OSError:
            os.remove(p)
        _CACHE['mtime'] = None
        return {'FINISHED'}


class MIXXER_OT_preset_reveal(bpy.types.Operator):
    """Show the saved looks in Finder (share them: they are small .json files)"""
    bl_idname = 'mixxer.preset_reveal'
    bl_label = 'Show Saved Looks'

    def execute(self, context):
        os.makedirs(PRESET_DIR, exist_ok=True)
        bpy.ops.wm.path_open(filepath=PRESET_DIR)
        return {'FINISHED'}


class MIXXER_OT_preset_import(bpy.types.Operator):
    """Add a look someone shared (.json) to My Looks"""
    bl_idname = 'mixxer.preset_import'
    bl_label = 'Import Look'

    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.json', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            d = json.load(open(self.filepath))
            assert isinstance(d, dict) and 'layers' in d
        except Exception:
            self.report({'ERROR'}, 'Not a Mixxer look file')
            return {'CANCELLED'}
        os.makedirs(PRESET_DIR, exist_ok=True)
        name = d.get('name') or os.path.splitext(os.path.basename(self.filepath))[0]
        with open(_fname(name), 'w') as f:
            json.dump(d, f, indent=1)
        _CACHE['mtime'] = None
        return {'FINISHED'}


def draw_presets(layout, context):
    box = layout.box()
    row = box.row(align=True)
    row.label(text='My Looks', icon='BOOKMARKS')
    row.operator('mixxer.preset_import', text='', icon='IMPORT')
    row.operator('mixxer.preset_reveal', text='', icon='FILEBROWSER')
    items = list_presets()
    cur = context.scene.get('mx_preset', '')
    col = box.column(align=True)
    for name, _ in items:
        r = col.row(align=True)
        r.operator('mixxer.preset_apply', text=name, icon='SHADING_RENDERED',
                   depress=(name == cur and context.scene.get('mx_look') == 'PRESET')).name = name
        op = r.operator('mixxer.preset_save', text='', icon='FILE_REFRESH')
        op.name, op.overwrite = name, True
        r.operator('mixxer.preset_delete', text='', icon='X').name = name
    if not items:
        col.label(text='Shape a look, then save it here', icon='INFO')
    r = box.row()
    r.scale_y = 1.2
    r.operator('mixxer.preset_save', text='Save Current Look...', icon='ADD')


CLASSES = [MIXXER_OT_preset_save, MIXXER_OT_preset_apply, MIXXER_OT_preset_delete, MIXXER_OT_preset_reveal,
           MIXXER_OT_preset_import]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
