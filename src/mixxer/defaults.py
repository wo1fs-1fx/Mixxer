"""Presets (v26): Mixxer's default presets - ready-made scenes by artist, one click each, shipped with Mixxer.

A preset is a whole look on the song at once: a visualizer (one of the Looks, often one of v26's), a set (often one of
v26's tunnels and corridors), the Visualizer Effects stacked on it, the accent, the camera and the grade. They come
from the artists' techniques for patterns, tunnels and repetition that move with the music (Bad Normals, CGMatter,
Ducky 3D, Eduard_ov, Iago Mota, TheMathewFlames, Max Hay, MTR Animation, XVNI): their techniques, not their scenes.
Everything they build is what the Looks, sets and effects build, so a preset plays, scrubs and renders exactly with
nothing running at render time, follows a new song, and can be changed and saved as a My Look like anything else.

    PRESETS[key] = (label, artist, icon, description, spec)
    apply(key, scene)   builds it on the current song (the Presets buttons: mixxer.apply_preset, one undo step)

A spec is plain data, applied in this order (the same steps as the Environment and Look buttons):
    palette   the accent (materials.PALETTES key); before the set, so the set keeps it rather than its own hint
    env       the set (envs.ENVS key) and 'env_knobs' {knob: value}; 'hide' [object names] of the set to leave out
              (Hex Sun's own sun, where the preset's visualizer is the sun)
    look      the Look (layers.LOOKS key); None for none (v28: a set that is the whole technique)
    plus      [Look keys] more Looks' visualizers added on top, in the first Look's framing (v34: the clash presets -
              TheMathewFlames' flat impact over a high-tech 3D tunnel); 'layers', 'place', 'mat' reach them by name
    layers    {input: value} on the Look's visualizers, or {layer name: {input: value}}
    surface   a Surface for every visualizer (surfaces.KINDS key)
    layer_palette  the Look's visualizers in this accent (a Look can bring its own: Shock Corona's is steel)
    place     {layer name or '*': {'loc': (x, y, z), 'rot': (x, y, z), 'scale': s}} where the Look's layers stand
    rig       the artist's own light, world, haze, ground and grade with the house stage off (v27: viz/rigs.py key, or
              (key, {option: value})); the next set takes it away and brings the house stage back
    mat       {layer name or '*': {'MX Glow': 3.0, 'MX Base Glow': 0.2, ...}} the layers' material knobs (after the
              surface; a colour knob takes '#rrggbb': 'MX Accent': '#3f7dff')
    fx        [(layer name or '*', effect key, {input: value}), ...] stacked on the Look's visualizers
    cam       {MX_CamCtrl knob: value} on top of the Look's framing (mode, radius, height, lens ...)
    post      the grade: exposure, look, bloom, threshold, saturation, vignette, grain, dispersion
    flash     the kick flash (Atmosphere & Light)
    vfx       a Visual FX preset (vfxpresets.PRESETS) put on the Stereo Out; the next preset without one takes
              off the one a preset brought (one you picked yourself stays)
"""
import bpy
from bpy.props import StringProperty

from .viz import envs, layers, materials, scene as stage

PRESETS = {}
ORDER = []
GROUPS = []          # [(artist, [keys])], in the order the panel shows them
ARTISTS = ['Bad Normals', 'CGMatter', 'Cinematic Cookie', 'Ducky 3D', 'Eduard_ov', 'Iago Mota', 'TheMathewFlames',
           'Max Hay', 'MTR Animation', 'Neb Motion', 'wo1fs', 'XVNI', 'FX Playlist', 'FX Playlist Fusions',
           'Fusion Mixes', 'Fusion Blends', 'Song Machines', 'Modular']


def preset(key, label, artist, icon, desc, **spec):
    PRESETS[key] = (label, artist, icon, desc, spec)
    ORDER.append(key)
    for a, ks in GROUPS:
        if a == artist:
            ks.append(key)
            break
    else:
        GROUPS.append((artist, [key]))
    GROUPS.sort(key=lambda g: ARTISTS.index(g[0]) if g[0] in ARTISTS else len(ARTISTS))


# ------------------------------------------------------------------------------------ applying one
def _layer_inputs(spec):
    """{layer name: {input: value}} for every visualizer of the Look ('*' = all of them)."""
    li = spec.get('layers') or {}
    if li and all(isinstance(v, dict) for v in li.values()):
        return li
    return {'*': li} if li else {}


def _for_layers(name):
    objs = layers.layer_objects()
    if name in (None, '*', ''):
        return objs
    return [o for o in objs if o.name[3:].split('.')[0] == name or o.name == name]


def _post(sc, d):
    for k, v in d.items():
        if k == 'exposure':                     # (the exposure driver: mx_exposure + mx_flash * kick)
            sc['mx_exposure'] = float(v)
            sc.update_tag()
        elif k == 'look':
            try:
                sc.view_settings.look = v
            except Exception as e:
                print('Mixxer preset: view look', v, e)
        else:
            envs._post_set({k: v})


def _remember_grade(sc, spec):
    """What the preset's grade and kick flash are about to change, kept on the scene (mx_preset_before) so the next
    preset puts it back first: a preset's bloom or flash never leaks into the next one (the sets do the same)."""
    import json
    keys = list(spec.get('post') or {})
    before = envs._post_get(keys) if keys else {}
    if spec.get('flash') is not None:
        before['__flash'] = float(sc.get('mx_flash', 0.0))
    if before:
        sc['mx_preset_before'] = json.dumps(before)
    elif 'mx_preset_before' in sc.keys():
        del sc['mx_preset_before']


def _restore_grade(sc):
    import json
    raw = sc.get('mx_preset_before')
    if 'mx_preset_before' in sc.keys():
        del sc['mx_preset_before']
    if not raw:
        return
    try:
        d = json.loads(raw)
    except Exception:
        return
    if '__flash' in d:
        sc['mx_flash'] = float(d.pop('__flash'))
        sc.update_tag()
    _post(sc, d)


def _plus_look(sc, extra, main):
    """v34: Look `extra`'s visualizers added to the ones there are, the camera kept where the main Look put it."""
    cc = bpy.data.objects.get('MX_CamCtrl')
    keep = {k: cc[k] for k, _d, _lo, _hi, _desc in stage.CAM_KNOBS if k in cc.keys()} if cc is not None else {}
    co = bpy.data.objects.get('CAM_Mixxer')
    dof = (co.data.dof.use_dof, co.data.dof.aperture_fstop, co.data.dof.focus_object) if co is not None else None
    layers.apply_look(extra, replace=False)
    if cc is not None:
        for k, v in keep.items():
            cc[k] = v
        cc.update_tag()
    if dof is not None:
        co.data.dof.use_dof, co.data.dof.aperture_fstop, co.data.dof.focus_object = dof
    st = getattr(sc, 'mixxer', None)
    if st is not None and cc is not None:
        try:
            st['cam_mode'] = int(cc.get('mode', 0))
        except Exception:
            pass
    sc['mx_look'] = main


def apply(key, scene=None):
    """Build preset `key` on the current song: the steps of the Environment and Look buttons, then its effects,
    framing and grade."""
    from .viz import effects, surfaces
    from . import vfxpresets
    sc = scene or bpy.context.scene
    label, artist, icon, desc, spec = PRESETS[key]
    if bpy.data.objects.get('CAM_Mixxer') is None:
        stage.build_stage(spec.get('palette') or sc.get('mx_palette', 'BLOOD'), sc.render.fps)
    st = getattr(sc, 'mixxer', None)
    pal = spec.get('palette')
    if pal and st is not None and st.palette != pal:
        st.palette = pal                         # its update re-tints the layers, lights and set
    if 'mx_cam_before' in sc.keys():
        del sc['mx_cam_before']                  # (the Look below sets its own framing)
    _restore_grade(sc)                           # the grade and kick flash the last preset changed come back first
    cc = bpy.data.objects.get('MX_CamCtrl')
    if cc is not None:                           # (v29: every preset starts from the house framing, so a knob the
        for k, d, _lo, _hi, _desc in stage.CAM_KNOBS:   # last one changed - Core Ring's still camera - stays behind)
            cc[k] = d
        cc.update_tag()
    envs.apply_env(spec.get('env', 'VOID'))
    if pal and st is not None and st.palette != pal:
        st.palette = pal                         # a set's accent hint gives way to the preset's
    for name in spec.get('hide') or []:          # (the set's own piece the preset's visualizer takes the place of)
        o = bpy.data.objects.get(name)
        if o is not None:
            o.hide_render = o.hide_viewport = True
    c = envs.ctrl()
    if c is not None and spec.get('env_knobs'):
        for k, v in spec['env_knobs'].items():
            if k in c.keys():
                c[k] = v
        c.update_tag()
    if spec.get('look', 'RIBBONS') is None:     # (v28: a set that is the whole technique - no visualizer)
        layers.clear_layers()
        sc['mx_look'] = ''
    else:
        layers.apply_look(spec.get('look', 'RIBBONS'))
        for extra in spec.get('plus') or []:    # (v34: another Look's visualizers on top - the clash presets -
            _plus_look(sc, extra, spec['look'])  # in the first Look's framing)
    envs.apply_camera_hint()
    for name, vals in _layer_inputs(spec).items():
        for o in _for_layers(name):
            m = layers.viz_mod(o)
            for k, v in vals.items():
                try:
                    layers.set_input(m, k, v)
                except Exception as e:
                    print('Mixxer preset %s: %s.%s = %r: %s' % (key, o.name, k, v, e))
    for name, pl in (spec.get('place') or {}).items():
        for o in _for_layers(name):
            if 'loc' in pl:
                o.location = pl['loc']
            if 'rot' in pl:
                o.rotation_euler = pl['rot']
            if 'scale' in pl:
                sv = pl['scale']
                o.scale = (sv, sv, sv) if isinstance(sv, (int, float)) else sv
            o.update_tag()
    if spec.get('rig'):                         # v27: the artist's own light and grade, the house stage off
        from .viz import rigs
        r = spec['rig']
        key_, opts = (r, None) if isinstance(r, str) else (r[0], r[1])
        try:
            rigs.apply(key_, opts)
        except Exception as e:
            print('Mixxer preset %s: rig %s: %s' % (key, key_, e))
    if spec.get('surface'):
        for o in layers.layer_objects():
            m = layers.viz_mod(o)
            mat = layers.get_input(m, 'Material') if m else None
            if mat is not None and o.get('mx_style') != 'PYRO':
                try:
                    surfaces.swap(mat, spec['surface'], sc.get('mx_palette', 'BLOOD'))
                except Exception as e:
                    print('Mixxer preset %s: surface %s: %s' % (key, spec['surface'], e))
    if spec.get('layer_palette'):               # the Look's visualizers in another accent (a Look may bring its own)
        for o in layers.layer_objects():
            m = layers.viz_mod(o)
            mat = layers.get_input(m, 'Material') if m else None
            if mat is not None:
                materials.set_palette(mat, spec['layer_palette'])
    for name, knobs in (spec.get('mat') or {}).items():
        for o in _for_layers(name):
            m = layers.viz_mod(o)
            mat = layers.get_input(m, 'Material') if m else None
            for nm, v in (knobs if mat is not None else {}).items():
                k = materials.knob(mat, nm)
                if k is not None:
                    k.default_value = materials.lin(v) + (1.0,) if isinstance(v, str) else v   # (v30: '#rrggbb')
    for name, knobs in (spec.get('sleeve_mat') or {}).items():   # (v33: a ring tunnel's own sleeve surface)
        for o in _for_layers(name):
            m = layers.viz_mod(o)
            try:
                mat = layers.get_input(m, 'Sleeve Material') if m else None
            except Exception:
                mat = None
            for nm, v in (knobs if mat is not None else {}).items():
                k = materials.knob(mat, nm)
                if k is not None:
                    k.default_value = materials.lin(v) + (1.0,) if isinstance(v, str) else v
    for name, fx_key, vals in spec.get('fx') or []:
        for o in _for_layers(name):
            if o.get('mx_style') == 'PYRO':
                continue
            try:
                effects.add(o, fx_key, vals)
            except Exception as e:
                print('Mixxer preset %s: effect %s on %s: %s' % (key, fx_key, o.name, e))
    cam = bpy.data.objects.get('MX_CamCtrl')
    if cam is not None and spec.get('cam'):
        for k, v in spec['cam'].items():
            if k in cam.keys():
                cam[k] = v
        cam.update_tag()
        if st is not None and 'mode' in spec['cam']:
            try:
                st['cam_mode'] = int(spec['cam']['mode'])
            except Exception:
                pass
    if spec.get('dof') is not None:
        co = bpy.data.objects.get('CAM_Mixxer')
        if co is not None:
            co.data.dof.use_dof = bool(spec['dof'])
            if spec.get('fstop'):
                co.data.dof.aperture_fstop = float(spec['fstop'])
    _remember_grade(sc, spec)
    if spec.get('post'):
        _post(sc, spec['post'])
    if spec.get('flash') is not None:
        sc['mx_flash'] = float(spec['flash'])
        sc.update_tag()
    # the Visual FX a preset brings (and takes off again, unless you picked a chain yourself since)
    brought = sc.get('mx_preset_vfx', '')
    want = spec.get('vfx') or ''
    try:
        if want and want in vfxpresets.PRESETS:
            vfxpresets.apply(want)
            sc['mx_vfx_preset'] = want
            sc['mx_preset_vfx'] = want
        elif brought and sc.get('mx_vfx_preset', '') == brought:
            vfxpresets.clear()
            from . import vfx
            vfx.sync(sc)
            sc['mx_vfx_preset'] = ''
            sc['mx_preset_vfx'] = ''
    except Exception as e:
        print('Mixxer preset %s: Visual FX %s: %s' % (key, want, e))
    if spec.get('fuse'):                            # (v42: a Fusion's world inside an old preset - viz/fxp_fuse.py)
        from .viz import fxp_fuse
        try:
            fxp_fuse.apply(spec['fuse'], key, sc)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print('Mixxer preset %s: its Fusion: %s' % (key, e))
    layers.rewire_all()
    from . import bake
    bake.tidy_data()                                # (v56: no source mesh left standing in the view)
    sc['mx_preset'] = key
    try:                                            # (v32: Preset Settings - the colours as the preset made them)
        from . import adjust
        adjust.collect(sc)
    except Exception as e:
        print('Mixxer preset %s: settings: %s' % (key, e))
    return key


# ------------------------------------------------------------------------------------ operator + panel
class MIXXER_OT_apply_preset(bpy.types.Operator):
    """Build this ready-made scene on the song: its visualizer, set, effects, accent, camera and grade"""
    bl_idname = 'mixxer.apply_preset'
    bl_label = 'Apply Preset'
    bl_options = {'REGISTER', 'UNDO'}
    key: StringProperty()

    @classmethod
    def description(cls, context, props):
        p = PRESETS.get(props.key)
        if not p:
            return cls.__doc__
        r = p[4].get('rig')
        if r:
            from .viz import rigs
            rk = r if isinstance(r, str) else r[0]
            if rk == 'FXP':
                if str(p[4].get('fxp', '')).startswith('sim_'):
                    return ('%s (%s). The scene whole, as it was made; its simulation is baked the first time, then '
                            'kept for every song' % (p[3], p[1]))
                return '%s (%s). The preset whole, as it was made, its FX Drive played by the song' % (p[3], p[1])
            if rk in rigs.RIGS:
                return '%s (%s). Lit by the artist\'s own light: %s' % (p[3], p[1], rigs.RIGS[rk][0])
        return '%s (%s)' % (p[3], p[1])

    def execute(self, context):
        if self.key not in PRESETS:
            return {'CANCELLED'}
        sc = context.scene
        from . import scenes
        cams = scenes.cams_on(sc)
        if cams:                                  # (Song Scenes: the shots are rebuilt on the new framing)
            scenes.section_cameras(sc, False)
        apply(self.key, sc)
        from . import orbits
        orbits.after_look(sc)                     # an orbit preset goes back on top of the preset's framing
        fxp = bool(PRESETS[self.key][4].get('fxp'))
        if cams and not fxp:                      # (v39: an FX Playlist preset frames itself with its own camera)
            scenes.section_cameras(sc, True)
        scenes.refresh(sc)
        try:                                      # section cameras frame the new visualizers, under the set
            from . import sectioncams
            sectioncams.after_look(sc)
            sectioncams.after_env(sc)
        except Exception as e:
            print('Mixxer section cameras after the preset:', e)
        sc.mixxer.active_layer = 0
        if sc.mixxer.busy and sc.mixxer.status.startswith('Baking'):
            return {'FINISHED'}                   # (v40: a simulation's first bake - its progress keeps the status)
        sc.mixxer.status = 'Preset: %s (%s)' % (PRESETS[self.key][0], PRESETS[self.key][1])
        if fxp and cams:
            sc.mixxer.status += ' - Song Scenes off: it frames itself'
        elif fxp and not sc.get('mx_fxp'):
            sc.mixxer.status = 'The FX Playlist package is not in this Mixxer (assets/fxp)'
        return {'FINISHED'}


class MIXXER_OT_house_stage(bpy.types.Operator):
    """Take the preset's own light away (its artist's lights, world, haze, ground and grade) and bring Mixxer's house
    stage back: its lights, wet floor, fog and grade. The set and the visualizers stay"""
    bl_idname = 'mixxer.house_stage'
    bl_label = 'House Stage Back'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from .viz import rigs
        sc = context.scene
        if not sc.get('mx_rig'):
            return {'CANCELLED'}
        rigs.remove()
        layers.rewire_all()
        sc.mixxer.status = 'The house stage is back'
        return {'FINISHED'}


def draw(layout, context, columns=2):
    """The Presets by artist, a button each (the one built last is pressed in)."""
    cur = context.scene.get('mx_preset', '')
    for artist, keys in GROUPS:
        keys = [k for k in keys if k in PRESETS]
        if not keys:
            continue
        layout.label(text=artist)
        g = layout.grid_flow(row_major=True, columns=columns, even_columns=True, align=True)
        for k in keys:
            label, _a, icon, _d, _s = PRESETS[k]
            g.operator('mixxer.apply_preset', text=label, icon=icon, depress=(k == cur)).key = k


CLASSES = [MIXXER_OT_apply_preset, MIXXER_OT_house_stage]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass


from . import defaults_list  # noqa: E402,F401  (the presets themselves: defaults_list.py registers them here)
