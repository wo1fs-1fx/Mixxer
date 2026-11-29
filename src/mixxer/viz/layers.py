"""Visualizer layers (objects carrying an MX_* geometry-nodes modifier) and one-click Looks."""
import bpy

from . import groups, materials, scene as stage

LAYER_COLL = 'MX_Visualizers'
STYLES = {
    'SCOPE': ('MX Scope', 'Waveform', 'The waveform as glowing tubes: line, ring or spiral, with trails'),
    'XY': ('MX XY', 'Oscilloscope', 'Left vs right (or delay) scope drawn in 3D'),
    'SPECTRUM': ('MX Spectrum', 'Spectrum', 'Spectrum history: terrain, lines, bars or ring'),
    'ORB': ('MX Orb', 'Orb', 'A sphere pushed out by the spectrum'),
    'SPLINE': ('MX Spline', 'Logo / Spline', 'Any curve, text or SVG logo as the visualizer: its outline wobbles, '
               'glows and emits echoes with the music'),
    'PYRO': ('MX Pyro', 'Pyro & Smoke', 'Flame jets, fireballs or CO2 smoke fired by the hits (kick, snare, the '
             'drop ...)'),
    # the artists' visualizers (groups_art.py): their techniques, not their scenes
    'COMETS': ('MX Comets', 'Comet Rings', 'The spectrum as rings, a comet running round each one: its tail and '
               'glow follow its band (Ducky 3D)'),
    'GLYPHS': ('MX Glyphs', 'Glyphs', 'The spectrum and its history as ASCII characters or digits (CGMatter)'),
    'SIGIL': ('MX Sigil', 'Sigil', 'The waveform walked as mirrored tribal strokes (Y2K)'),
    'THORNS': ('MX Thorns', 'Thorn Halo', 'The spectrum as a halo of needle thorns, older halos inside (Y2K)'),
    'CANDLES': ('MX Candles', 'Candles', 'Rows of candles whose flames grow and flicker with their band (XVNI)'),
}
CURTAIN_STYLES = set()     # the newer kinds that hide lines behind black solids too (looks_v26.py adds them)
ICONS = {'SCOPE': 'IPO_SINE', 'XY': 'FORCE_HARMONIC', 'SPECTRUM': 'ALIGN_JUSTIFY', 'ORB': 'SHADING_SOLID',
         'SPLINE': 'OUTLINER_OB_CURVE', 'PYRO': 'FORCE_FLUIDFLOW', 'COMETS': 'PARTICLES', 'GLYPHS': 'FONT_DATA',
         'SIGIL': 'GREASEPENCIL', 'THORNS': 'LIGHT_SUN', 'CANDLES': 'LIGHT_POINT'}


# ------------------------------------------------------------------------------------ modifier inputs (5.2 API)
def _iface_inputs(tree):
    return [i for i in tree.interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'INPUT']


def input_item(mod, name):
    for i in _iface_inputs(mod.node_group):
        if i.name == name:
            return i
    raise KeyError('%s has no input %r' % (mod.node_group.name, name))


def input_slot(mod, name):
    """The modifier's value holder for a group input (Blender 5: mod.properties.inputs.<identifier>)."""
    it = input_item(mod, name)
    return getattr(mod.properties.inputs, it.identifier)


def set_input(mod, name, value):
    slot = input_slot(mod, name)
    slot.value = value
    # Blender 5.2 does not re-evaluate the modifier when an input is written this way: tag the object
    mod.id_data.update_tag()


def get_input(mod, name):
    return input_slot(mod, name).value


def viz_mod(obj):
    if obj is None:
        return None
    for m in obj.modifiers:
        if m.type == 'NODES' and m.node_group and m.node_group.name.startswith('MX '):
            return m
    return None


def wire_data(mod, scn=None):
    """Point a layer at the scene's MX_DATA_* objects and timing."""
    scn = scn or bpy.context.scene
    ch = bpy.data.objects.get('MX_DATA_Chan')
    sp = bpy.data.objects.get('MX_DATA_Spec')
    wv = bpy.data.objects.get('MX_DATA_Wave')
    if ch is not None:
        set_input(mod, 'Chan Data', ch)
        set_input(mod, 'Start Frame', int(ch.get('mx_start', scn.frame_start)))
        set_input(mod, 'FPS', float(ch.get('mx_fps', scn.render.fps)))
        set_input(mod, 'Bands', int(ch.get('mx_bands', 64)))
        set_input(mod, 'Wave Rate', float(ch.get('mx_wave_sr', 8000.0)))
    if sp is not None:
        set_input(mod, 'Spec Data', sp)
    if wv is not None:
        set_input(mod, 'Wave Data', wv)
    if mod.node_group is not None and any(i.name == 'Paths' for i in _iface_inputs(mod.node_group)) and \
            get_input(mod, 'Paths') is None:           # a Sim Lab effect's paths (made again if they went missing)
        from . import effects
        k = effects.kind_of(mod)
        o = effects._sim.data_for(k) if k else None
        if o is not None:
            set_input(mod, 'Paths', o)


def data_mods(obj):
    """Every Mixxer modifier on a visualizer that reads the song: its own, then Balls and the Visualizer Effects
    stacked after it."""
    out = []
    for m in (obj.modifiers if obj is not None else ()):
        if m.type != 'NODES' or m.node_group is None or not m.node_group.name.startswith('MX '):
            continue
        if any(i.name == 'Chan Data' for i in _iface_inputs(m.node_group)):
            out.append(m)
    return out


def rewire_all():
    objs = list(layer_objects())
    c = bpy.data.collections.get('MX_Env')
    if c is not None:
        objs += [o for o in c.objects if o.get('mx_style')]
    for o in objs:
        for m in data_mods(o):
            wire_data(m)


def layer_objects():
    c = bpy.data.collections.get(LAYER_COLL)
    return [o for o in c.objects if o.get('mx_style')] if c else []


# ------------------------------------------------------------------------------------ create / remove
STYLE_INPUTS = {}       # v28: a kind's own starting inputs where it shares a group (Core Ring: Layout Ring)


def add_layer(style='SCOPE', name=None, palette=None, inputs=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0,
              glow=None, to_env=False, surface=None):
    """to_env: the layer belongs to the environment (MX_Env: an LED wall, say), not to the Look's visualizers.
    surface: what it is made of (surfaces.KINDS: Dark Metal by default, Hologram, Rim Light, Chrome ...)."""
    tree = groups.ensure(STYLES[style][0])
    if STYLE_INPUTS.get(style):
        inputs = dict(STYLE_INPUTS[style], **(inputs or {}))
    if tuple(loc) == (0, 0, 0):                 # where the new kinds stand by default
        loc = {'PYRO': (0.0, 3.0, -1.6), 'SPLINE': (0.0, 0.0, 2.4)}.get(style, loc)
    c = stage.coll('MX_Env' if to_env else LAYER_COLL)
    base = name or STYLES[style][1]
    me = bpy.data.meshes.new('MX_' + base)
    o = bpy.data.objects.new('MX_' + base, me)
    c.objects.link(o)
    o['mx_style'] = style
    o['mixxer'] = 1
    if to_env:
        o['mx_env'] = 1
    o.location, o.rotation_euler = loc, rot
    o.scale = (scale, scale, scale)
    mod = o.modifiers.new('Mixxer', 'NODES')
    mod.node_group = tree
    pal = palette or bpy.context.scene.get('mx_palette', 'BLOOD')
    if style == 'PYRO':
        mat = materials.pyro_material('MX_Pyro_' + o.name[3:], pal)
    elif surface and surface != 'METAL':
        from . import surfaces
        mat = surfaces.make(surface, 'MX_Viz_' + o.name[3:], pal)
    else:
        mat = materials.viz_material('MX_Viz_' + o.name[3:], pal)
    if glow is not None:
        materials.knob(mat, 'MX Glow').default_value = glow
    set_input(mod, 'Material', mat)
    if style in ('SPECTRUM', 'SCOPE') or style in CURTAIN_STYLES:
        set_input(mod, 'Curtain Material', materials.black_material())
    if style == 'CANDLES':                      # the wax under the flames
        set_input(mod, 'Wax Material', materials.wax_material())
    if style == 'SPLINE':
        if glow is None:                        # an outline should glow even where the sound is quiet
            materials.knob(mat, 'MX Glow').default_value = 4.0
            materials.knob(mat, 'MX Base Glow').default_value = 0.25
            materials.knob(mat, 'MX Gamma').default_value = 1.3
        # the solid logo: the same dark metal, lit a little on the kick
        lm = materials.viz_material('MX_Logo_' + o.name[3:], pal, glow=1.2)
        materials.knob(lm, 'MX Roughness').default_value = 0.28
        set_input(mod, 'Logo Material', lm)
    wire_data(mod)
    for k, v in (inputs or {}).items():
        try:
            set_input(mod, k, v)
        except Exception as e:
            print('Mixxer: input %s=%r: %s' % (k, v, e))
    return o


def remove_layer(o):
    mats = []
    m = viz_mod(o)
    if m:
        for k in ('Material', 'Logo Material', 'Wax Material'):
            try:
                mats.append(get_input(m, k))
            except Exception:
                pass
    me = o.data
    bpy.data.objects.remove(o)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)
    for mat in mats:
        if mat and mat.users == 0:
            bpy.data.materials.remove(mat)


def clear_layers():
    for o in list(layer_objects()):
        remove_layer(o)
    c = bpy.data.collections.get(LAYER_COLL)
    if c:
        for o in list(c.objects):
            if o.name.startswith('MX_Label_'):
                cu = o.data
                bpy.data.objects.remove(o)
                if cu and cu.users == 0:
                    bpy.data.curves.remove(cu)


# ------------------------------------------------------------------------------------ Looks
def _cam(dof=None, fstop=2.8, focus=None, **kw):
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        return
    for k, v in kw.items():
        ctrl[k] = v
    ctrl.update_tag()  # drivers read these knobs: Python edits must tag the object
    cam = bpy.data.objects.get('CAM_Mixxer')
    if cam is not None:
        d = cam.data.dof
        d.use_dof = bool(dof)
        d.aperture_fstop = fstop
        d.focus_object = bpy.data.objects.get(focus or 'MX_CamTarget')
    try:
        bpy.context.scene.mixxer['cam_mode'] = int(kw.get('mode', ctrl.get('mode', 0)))
    except Exception:
        pass


def _label(text, parent, x, z=0.0, size=0.32):
    """Small stencil label next to a layer (Stem Stack): dark metal letters with glowing edges."""
    import os
    cu = bpy.data.curves.new('MX_Label_' + text, 'FONT')
    cu.body = text.upper()
    cu.align_x, cu.align_y = 'LEFT', 'CENTER'
    cu.extrude, cu.bevel_depth = 0.02, 0.004
    for fp in ('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf', '/System/Library/Fonts/Supplemental/Impact.ttf'):
        if os.path.exists(fp):
            try:
                cu.font = bpy.data.fonts.load(fp, check_existing=True)
                break
            except Exception:
                pass
    o = bpy.data.objects.new('MX_Label_' + text, cu)
    stage.coll(LAYER_COLL).objects.link(o)
    o.parent = parent
    o.location = (x, 0.0, z)
    o.rotation_euler = (1.5708, 0.0, 0.0)
    o.scale = (size, size, size)
    o['mixxer'] = 1
    cu.materials.append(materials.edge_glow_material('MX_Label_Mat', bpy.context.scene.get('mx_palette', 'BLOOD'),
                                                     strength=5.0))
    return o


LOOKS = {}
# the band of camera heights each Look reads best from (degrees above the horizon, seen from its centre): its waves
# and bars stand up (seen from too high they're edges), or lie on the floor (too low and they're a line). Section
# cameras keep their moves inside it when Fit Shots to the Look is on (sectioncams.py)
CAM_BAND = {
    'RIBBONS': (12, 45), 'TUNNEL': (-5, 40), 'SCOPE': (-10, 40), 'LINES': (15, 50), 'CITY': (10, 60),
    'ORB': (-10, 60), 'STEMS': (5, 40), 'SPIRAL': (-10, 45), 'WALL': (-5, 40), 'PULSE': (25, 90),
    'TERRAIN': (12, 55), 'HALO': (-10, 45), 'STEREO': (-10, 40), 'DUO': (8, 40), 'EQ': (-5, 35), 'TOWER': (0, 90),
    'SPEC_TUNNEL': (-10, 40), 'PLANET': (0, 70), 'EKG': (0, 35), 'LISSAJOUS': (-10, 60), 'STEM_RINGS': (25, 90),
    'CURTAIN': (-5, 40), 'CROSS': (8, 40),
}
# Looks that face one way (a wall, a row of bars, one line with its echoes behind): from the side they're edge-on,
# from behind dark or mirrored. Fit Shots to the Look keeps the camera within this many degrees of their front
# (unchanged up to half of it, then eased; a camera going round behind comes back round the front: a turntable
# becomes a sway). The others (ribbons and lines with depth, rings, tunnels, orbs, the city) read from all round.
CAM_FRONT = {'WALL': 50, 'CURTAIN': 50, 'EQ': 55, 'EKG': 45}


def look(key, label, desc, icon='NONE'):
    def deco(fn):
        LOOKS[key] = (label, desc, icon, fn)
        return fn
    return deco


@look('RIBBONS', 'Waveform Ribbons', 'The 2D waveform lifted into 3D: each moment a glowing ribbon, the history '
      'stacked behind it', 'IPO_SINE')
def _ribbons(stems):
    add_layer('SCOPE', 'Ribbons', glow=3.2, loc=(0, -6, -0.3),
              inputs={'Shape': 'Line', 'Points': 420, 'Width': 12.0, 'Trails': 40, 'Trail Step (frames)': 1.5,
                      'Trail Spacing': 0.42, 'Amplitude': 1.15, 'Window (ms)': 60.0, 'Smoothing (ms)': 1.6,
                      'Thickness': 0.02, 'Trail Fade': 0.62, 'Hidden Lines': True, 'End Taper': 0.2})
    _cam(mode=0, radius=17.0, height=6.5, target_z=0.0, lens=38.0, orbit_range=40.0, bars_per_orbit=16.0)


@look('TUNNEL', 'Waveform Tunnel', 'Rings of the waveform stacked into a tunnel you fly down', 'MESH_TORUS')
def _tunnel(stems):
    add_layer('SCOPE', 'Tunnel', inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 2.4, 'Trails': 90,
                                         'Trail Step (frames)': 1.0, 'Trail Spacing': 0.55, 'Amplitude': 0.55,
                                         'Window (ms)': 45.0, 'Thickness': 0.018, 'End Taper': 0.08,
                                         'Spin (turns per bar)': 0.06, 'Trail Fade': 0.95})
    _cam(mode=3, radius=6.0, target_z=0.0, lens=22.0, shake=0.04)


@look('SCOPE', 'Oscilloscope', 'The bass drawn against itself a few ms later (a Lissajous scope), its '
      'persistence trailing into depth', 'FORCE_HARMONIC')
def _scope(stems):
    src = 'Bass' if 'bass' in stems else 'Mix'
    add_layer('XY', 'Scope', palette='STEEL', glow=4.0,
              inputs={'Source': src, 'Mode': 'Delay', 'Delay (ms)': 4.0, 'Smoothing (ms)': 4.0,
                      'Window (ms)': 30.0, 'Points': 600, 'Scale': 2.6, 'Depth': 0.0, 'Trails': 12,
                      'Trail Step (frames)': 1.0, 'Trail Spacing': 0.45, 'Thickness': 0.008, 'Trail Fade': 0.95,
                      'Twist (turns)': 0.0, 'Spin (turns per bar)': 0.0625})
    _cam(mode=0, radius=8.0, height=1.0, target_z=0.0, lens=42.0, orbit_range=30.0, bars_per_orbit=8.0)


@look('LINES', 'Spectrum Lines', '"Unknown Pleasures" spectrum history, low camera', 'ALIGN_JUSTIFY')
def _lines(stems):
    add_layer('SPECTRUM', 'Lines', glow=2.6, loc=(0, -7, -0.4),
              inputs={'Mode': 'Lines', 'Rows': 56, 'Columns': 56, 'Depth': 18.0, 'Width': 13.0, 'Height': 2.2,
                      'Thickness': 0.02, 'Fade': 0.6})
    _cam(mode=0, radius=19.0, height=9.0, target_z=0.0, lens=40.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('CITY', 'Bar City', 'Spectrum bars with history rows: a city that grows on the beat', 'MOD_BUILD')
def _city(stems):
    add_layer('SPECTRUM', 'City', glow=1.1, loc=(0, 0, -1.55),
              inputs={'Mode': 'Bars', 'Rows': 26, 'Columns': 40, 'Depth': 14.0, 'Width': 14.0, 'Height': 3.2,
                      'Bar Size': 0.7, 'Mirror': True, 'Curve': 2.2})
    _cam(mode=0, radius=19.0, height=8.5, target_z=-0.6, lens=32.0, orbit_range=140.0, bars_per_orbit=32.0)


@look('ORB', 'Ring + Orb', 'A spectrum ring around a breathing orb', 'SHADING_SOLID')
def _orb(stems):
    add_layer('ORB', 'Orb', glow=1.0, inputs={'Radius': 1.25, 'Spikes': 0.55, 'Noise': 0.18})
    add_layer('SPECTRUM', 'Ring', glow=1.4, inputs={'Mode': 'Ring', 'Rows': 1, 'Columns': 48, 'Ring Radius': 2.5,
                                                    'Height': 1.0, 'Bar Size': 0.55, 'Curve': 2.0,
                                                    'Spin (turns per bar)': 0.0625})
    _cam(mode=0, radius=9.5, height=0.8, target_z=0.1, lens=35.0, orbit_range=80.0, bars_per_orbit=16.0)


@look('STEMS', 'Stem Stack', 'Each stem as its own waveform ribbon, stacked: see the split in 3D', 'NLA')
def _stems(stems):
    order = [s for s in ('Drums', 'Bass', 'Vocals', 'Other', 'Guitar', 'Keys') if s.lower() in stems] or ['Mix']
    n = len(order)
    gap = 0.95
    for i, s in enumerate(order):
        z = 1.1 + (n - 1) * gap / 2 - i * gap
        lay = add_layer('SCOPE', 'Stem ' + s, loc=(0, 0, z), glow=2.6 if i == 0 else 2.0,
                  inputs={'Source': s, 'Shape': 'Line', 'Points': 420, 'Width': 11.0, 'Trails': 14,
                          'Trail Spacing': 0.42, 'Amplitude': 0.42, 'Thickness': 0.016, 'Window (ms)': 60.0,
                          'Smoothing (ms)': 1.0,
                          'React To': {'Drums': 'Kick', 'Bass': 'Bass', 'Vocals': 'Vocals'}.get(s, 'Mix')})
        _label(s, lay, -5.5, 0.42)
    _cam(mode=0, radius=12.5, height=1.6, target_z=1.1, lens=30.0, orbit_range=40.0, bars_per_orbit=16.0)


@look('SPIRAL', 'Waveform Spiral', 'The waveform wound into a spiral; its history recedes into a vortex', 'FORCE_VORTEX')
def _spiral(stems):
    add_layer('SCOPE', 'Spiral', glow=2.8, loc=(0, -2.0, 0.6),
              inputs={'Shape': 'Spiral', 'Points': 900, 'Radius': 3.0, 'Turns': 4.0, 'Window (ms)': 140.0,
                      'Amplitude': 0.5, 'Trails': 28, 'Trail Step (frames)': 1.0, 'Trail Spacing': 0.36,
                      'Trail Direction': 'Back', 'Trail Fade': 0.9, 'Thickness': 0.016, 'End Taper': 0.05,
                      'Spin (turns per bar)': 0.125, 'Smoothing (ms)': 1.2})
    _cam(mode=0, radius=11.0, height=1.8, target_z=0.6, lens=30.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('WALL', 'Waveform Wall', "Each moment's waveform stacked on the last into a rising wall of history", 'ALIGN_TOP')
def _wall(stems):
    add_layer('SCOPE', 'Wall', glow=2.6, loc=(0, 1.0, -1.25), rot=(-0.5, 0, 0),
              inputs={'Shape': 'Line', 'Points': 480, 'Width': 15.0, 'Trails': 56, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.16, 'Trail Direction': 'Up', 'Amplitude': 0.34, 'Window (ms)': 70.0,
                      'Thickness': 0.014, 'Trail Fade': 0.8, 'End Taper': 0.15, 'Smoothing (ms)': 1.0,
                      'Hidden Lines': False, 'Kick Pulse': 0.06})
    _cam(mode=0, radius=16.0, height=1.4, target_z=2.0, lens=32.0, orbit_range=50.0, bars_per_orbit=16.0)


@look('PULSE', 'Pulse Rings', 'Waveform rings on the floor that ripple outward from the centre', 'MESH_CIRCLE')
def _pulse(stems):
    add_layer('SCOPE', 'Rings', glow=3.0, loc=(0, 0, -1.3), rot=(1.5708, 0, 0),
              inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 0.9, 'Trails': 42, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.35, 'Trail Direction': 'Grow', 'Amplitude': 0.22, 'Window (ms)': 50.0,
                      'Thickness': 0.02, 'Trail Fade': 0.92, 'End Taper': 0.04, 'Kick Pulse': 0.25,
                      'Smoothing (ms)': 1.0})
    _cam(mode=0, radius=10.0, height=7.5, target_z=-1.3, lens=30.0, orbit_range=60.0, bars_per_orbit=16.0)


@look('TERRAIN', 'Spectrum Terrain', 'The spectrum over time as a landscape you skim over: lows in the middle', 'RNDCURVE')
def _terrain(stems):
    lay = add_layer('SPECTRUM', 'Terrain', glow=0.9, loc=(0, -5.0, -1.45),
                    inputs={'Mode': 'Terrain', 'Rows': 64, 'Columns': 56, 'Depth': 24.0, 'Width': 18.0, 'Height': 3.0,
                            'Mirror': True, 'Curve': 2.8, 'Fade': 0.8})
    mat = get_input(viz_mod(lay), 'Material')
    materials.knob(mat, 'MX Gamma').default_value = 3.0
    materials.knob(mat, 'MX Base Glow').default_value = 0.0
    _cam(mode=0, radius=15.0, height=5.0, target_z=-0.4, lens=30.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('HALO', 'Halo', 'A ring of spectrum bars around a tunnel of waveform rings', 'LIGHT_SUN')
def _halo(stems):
    add_layer('SPECTRUM', 'Halo Bars', glow=1.5, loc=(0, 0, 0.4),
              inputs={'Mode': 'Ring', 'Rows': 1, 'Columns': 64, 'Ring Radius': 3.4, 'Height': 1.5, 'Bar Size': 0.5,
                      'Curve': 1.8, 'Spin (turns per bar)': 0.03})
    add_layer('SCOPE', 'Halo Rings', glow=2.4, loc=(0, 0, 0.4),
              inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 2.0, 'Trails': 30, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.32, 'Amplitude': 0.42, 'Window (ms)': 50.0, 'Thickness': 0.014,
                      'Trail Fade': 0.95, 'End Taper': 0.04, 'Spin (turns per bar)': -0.06})
    _cam(mode=0, radius=10.0, height=0.9, target_z=0.4, lens=32.0, orbit_range=40.0, bars_per_orbit=16.0)


@look('STEREO', 'Stereo Field', 'A goniometer: the stereo image of the mix drawn in 3D, its history running back',
      'ORIENTATION_GIMBAL')
def _stereo(stems):
    add_layer('XY', 'Stereo', palette='MOON', glow=3.2, loc=(0, 0, 0.6),
              inputs={'Source': 'Mix (stereo)', 'Mode': 'Goniometer', 'Points': 600, 'Window (ms)': 14.0,
                      'Scale': 2.0, 'Depth': 0.0, 'Smoothing (ms)': 1.4, 'Trails': 18, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.6, 'Trail Fade': 0.95, 'Thickness': 0.008, 'Spin (turns per bar)': 0.0})
    _cam(mode=0, radius=8.5, height=1.4, target_z=0.6, lens=38.0, orbit_range=34.0, bars_per_orbit=8.0)


@look('DUO', 'Drums & Bass', 'Drums above, bass below: two ribbons mirrored across the floor line', 'MOD_MIRROR')
def _duo(stems):
    top = 'Drums' if 'drums' in stems else 'Mix'
    bot = 'Bass' if 'bass' in stems else 'Mix'
    add_layer('SCOPE', 'Drums', glow=3.0, loc=(0, -4.0, 1.0),
              inputs={'Source': top, 'React To': 'Kick', 'Shape': 'Line', 'Points': 420, 'Width': 13.0, 'Trails': 26,
                      'Trail Spacing': 0.42, 'Amplitude': 0.75, 'Window (ms)': 50.0, 'Thickness': 0.016,
                      'Trail Fade': 0.7, 'End Taper': 0.2, 'Smoothing (ms)': 0.8})
    add_layer('SCOPE', 'Bass', palette='STEEL', glow=3.0, loc=(0, -4.0, -0.4), rot=(3.14159, 0, 0),
              inputs={'Source': bot, 'React To': 'Bass', 'Shape': 'Line', 'Points': 420, 'Width': 13.0, 'Trails': 26,
                      'Trail Spacing': -0.42, 'Amplitude': 0.75, 'Window (ms)': 90.0, 'Thickness': 0.016,
                      'Trail Fade': 0.7, 'End Taper': 0.2, 'Smoothing (ms)': 2.0})
    _cam(mode=0, radius=15.0, height=2.0, target_z=0.3, lens=36.0, orbit_range=34.0, bars_per_orbit=16.0)


@look('EQ', 'Equalizer', 'Classic mirrored equalizer bars standing on the wet floor', 'SEQ_HISTOGRAM')
def _eq(stems):
    add_layer('SPECTRUM', 'EQ', glow=0.9, loc=(0, 0, -1.58),
              inputs={'Mode': 'Bars', 'Rows': 1, 'Columns': 36, 'Width': 15.0, 'Height': 4.6, 'Bar Size': 0.78,
                      'Mirror': True, 'Curve': 2.3, 'Depth': 0.0, 'Kick Pulse': 0.08})
    _cam(mode=0, radius=14.0, height=1.2, target_z=1.0, lens=34.0, orbit_range=28.0, bars_per_orbit=16.0)


@look('TOWER', 'Ring Tower', 'Waveform rings stacking upward into a twisting tower', 'MESH_CYLINDER')
def _tower(stems):
    add_layer('SCOPE', 'Tower', glow=2.6, loc=(0, 0, -1.5),
              inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 1.7, 'Trails': 64, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.11, 'Trail Direction': 'Up', 'Amplitude': 0.32, 'Window (ms)': 40.0,
                      'Thickness': 0.014, 'Trail Fade': 0.85, 'End Taper': 0.04, 'Spin (turns per bar)': 0.125,
                      'Kick Pulse': 0.1, 'Smoothing (ms)': 1.0})
    _cam(mode=0, radius=18.0, height=2.6, target_z=2.3, lens=28.0, orbit_range=360.0, bars_per_orbit=32.0)


@look('SPEC_TUNNEL', 'Spectrum Tunnel', 'Rings of spectrum bars running off into a tunnel you fly down',
      'MOD_SCREW')
def _spec_tunnel(stems):
    add_layer('SPECTRUM', 'Spectrum Tunnel', glow=1.3, loc=(0, 2.0, 0.0),
              inputs={'Mode': 'Ring', 'Rows': 44, 'Columns': 40, 'Ring Radius': 2.8, 'Height': 1.3,
                      'Bar Size': 0.55, 'Curve': 2.0, 'Depth': 36.0, 'Fade': 0.85, 'Mirror': True,
                      'Spin (turns per bar)': 0.03, 'Kick Pulse': 0.1})
    _cam(mode=3, radius=6.0, target_z=0.0, lens=20.0, shake=0.03)


@look('PLANET', 'Planet Rings', 'A breathing orb with waveform rings orbiting it like a planet', 'MESH_UVSPHERE')
def _planet(stems):
    add_layer('ORB', 'Planet', glow=0.55, loc=(0, 0, 0.6),
              inputs={'Radius': 1.15, 'Spikes': 0.45, 'Noise': 0.14, 'Spin (turns per bar)': 0.06})
    add_layer('SCOPE', 'Planet Rings', glow=2.8, loc=(0, 0, 0.6), rot=(1.32, 0.0, 0.35),
              inputs={'Shape': 'Ring', 'Points': 400, 'Radius': 2.1, 'Trails': 26, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.07, 'Trail Direction': 'Grow', 'Amplitude': 0.16, 'Window (ms)': 35.0,
                      'Thickness': 0.01, 'Trail Fade': 0.9, 'End Taper': 0.02, 'Spin (turns per bar)': 0.0625,
                      'Smoothing (ms)': 1.2})
    _cam(mode=0, radius=9.0, height=1.6, target_z=0.6, lens=34.0, orbit_range=60.0, bars_per_orbit=16.0)


@look('EKG', 'Heartbeat', 'One long bright line like a heart monitor, its echoes fading behind it', 'IPO_ELASTIC')
def _ekg(stems):
    src = 'Drums' if 'drums' in stems else 'Mix'
    add_layer('SCOPE', 'Heartbeat', glow=4.0, loc=(0, -1.0, 0.4),
              inputs={'Source': src, 'Shape': 'Line', 'Points': 1400, 'Width': 17.0, 'Trails': 7,
                      'Trail Step (frames)': 3.0, 'Trail Spacing': 0.9, 'Trail Direction': 'Back',
                      'Amplitude': 1.6, 'Window (ms)': 1400.0, 'Thickness': 0.02, 'Thickness by Level': 1.2,
                      'Trail Fade': 0.92, 'End Taper': 0.12, 'Smoothing (ms)': 2.5, 'Hidden Lines': False,
                      'Kick Pulse': 0.05})
    _cam(mode=1, radius=13.0, height=1.0, target_z=0.4, lens=36.0)


@look('LISSAJOUS', 'Lissajous', 'Left against right as a smooth Lissajous figure that twists, its history '
      'trailing back', 'FORCE_MAGNETIC')
def _lissajous(stems):
    add_layer('XY', 'Lissajous', glow=3.2, loc=(0, 0, 0.6),
              inputs={'Source': 'Mix (stereo)', 'Mode': 'XY', 'Points': 900, 'Window (ms)': 30.0, 'Scale': 2.2,
                      'Depth': 0.0, 'Smoothing (ms)': 6.0, 'Trails': 24, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.35, 'Trail Fade': 0.92, 'Thickness': 0.008, 'Twist (turns)': 0.6,
                      'Spin (turns per bar)': 0.0625, 'Kick Pulse': 0.12})
    _cam(mode=0, radius=9.0, height=1.2, target_z=0.6, lens=35.0, orbit_range=40.0, bars_per_orbit=16.0)


@look('STEM_RINGS', 'Stem Rings', 'Every stem as its own ring on the floor, inside each other like a speaker cone',
      'PROP_CON')
def _stem_rings(stems):
    order = [s for s in ('Drums', 'Bass', 'Vocals', 'Other', 'Guitar', 'Keys') if s.lower() in stems] or ['Mix']
    for i, s in enumerate(order):
        add_layer('SCOPE', 'Ring ' + s, glow=3.0 - 0.3 * i, loc=(0, 0, -1.35 + 0.05 * i), rot=(1.5708, 0, 0),
                  inputs={'Source': s, 'Shape': 'Ring', 'Points': 360, 'Radius': 1.0 + 0.85 * i, 'Trails': 14,
                          'Trail Step (frames)': 1.0, 'Trail Spacing': 0.12, 'Trail Direction': 'Up',
                          'Amplitude': 0.3, 'Window (ms)': 45.0, 'Thickness': 0.016, 'Trail Fade': 0.9,
                          'End Taper': 0.03, 'Spin (turns per bar)': 0.0625 * (1 if i % 2 == 0 else -1),
                          'React To': {'Drums': 'Kick', 'Bass': 'Bass', 'Vocals': 'Vocals'}.get(s, 'Mix'),
                          'Smoothing (ms)': 1.0})
    _cam(mode=0, radius=10.5, height=6.0, target_z=-1.0, lens=30.0, orbit_range=90.0, bars_per_orbit=16.0)


@look('CURTAIN', 'Spectrum Wall', 'A wall of glowing blocks: the spectrum scrolling upward like a waterfall, a '
      'waveform in front', 'MOD_WAVE')
def _curtain(stems):
    add_layer('SPECTRUM', 'Spectrum Wall', glow=0.7, loc=(0, 4.0, -1.6), rot=(1.5708, 0, 0),
              inputs={'Mode': 'Bars', 'Rows': 26, 'Columns': 48, 'Mirror': True, 'Width': 16.0, 'Depth': 9.0,
                      'Height': 0.9, 'Bar Size': 0.8, 'Curve': 2.4, 'Fade': 0.7, 'Kick Pulse': 0.05})
    add_layer('SCOPE', 'Front Line', glow=3.4, loc=(0, -1.5, -0.4),
              inputs={'Shape': 'Line', 'Points': 600, 'Width': 16.0, 'Trails': 4, 'Trail Spacing': 0.3,
                      'Amplitude': 0.8, 'Window (ms)': 70.0, 'Thickness': 0.02, 'Trail Fade': 0.8,
                      'End Taper': 0.2, 'Smoothing (ms)': 1.2})
    _cam(mode=0, radius=16.0, height=1.6, target_z=2.2, lens=30.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('CROSS', 'Crossfire', 'Two waveforms crossing in an X, drums one way and bass the other', 'X')
def _cross(stems):
    a = 'Drums' if 'drums' in stems else 'Mix'
    b = 'Bass' if 'bass' in stems else 'Mix'
    add_layer('SCOPE', 'Cross A', glow=3.0, loc=(0, 0, 0.4), rot=(0, 0, 0.75),
              inputs={'Source': a, 'React To': 'Kick', 'Shape': 'Line', 'Points': 480, 'Width': 20.0,
                      'Trails': 24, 'Trail Spacing': 0.34, 'Trail Direction': 'Back', 'Amplitude': 0.8,
                      'Window (ms)': 55.0, 'Thickness': 0.016, 'Trail Fade': 0.8, 'End Taper': 0.25,
                      'Smoothing (ms)': 0.8})
    add_layer('SCOPE', 'Cross B', palette='STEEL', glow=3.0, loc=(0, 0, 0.4), rot=(0, 0, -0.75),
              inputs={'Source': b, 'React To': 'Bass', 'Shape': 'Line', 'Points': 480, 'Width': 20.0,
                      'Trails': 24, 'Trail Spacing': 0.34, 'Trail Direction': 'Back', 'Amplitude': 0.8,
                      'Window (ms)': 90.0, 'Thickness': 0.016, 'Trail Fade': 0.8, 'End Taper': 0.25,
                      'Smoothing (ms)': 2.0})
    _cam(mode=0, radius=14.0, height=3.2, target_z=0.4, lens=32.0, orbit_range=50.0, bars_per_orbit=16.0)


# ------------------------------------------------------------------------------------ the artists' Looks
# Their techniques as the driving force, not their scenes: Max Hay's never-flat emission, Ducky 3D's few hot
# comets, CGMatter's glyph grids, Y2K's chrome sigils and thorn halos, XVNI's candles, wo1fs' tritone and phosphor.
def _mat_of(lay):
    return get_input(viz_mod(lay), 'Material')


@look('HOLO_STACK', 'Hologram Stack', 'Waveform rings stacking up as a see-through hologram: code rows and scan '
      'bands in the glow, the live ring hot and the history fading to a tenth (Max Hay)', 'MESH_CYLINDER')
def _holo_stack(stems):
    add_layer('SCOPE', 'Hologram', surface='HOLOGRAM', glow=3.4, loc=(0, 0, -1.45),
              inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 2.0, 'Trails': 46, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.09, 'Trail Direction': 'Up', 'Amplitude': 0.3, 'Window (ms)': 40.0,
                      'Thickness': 0.013, 'Trail Fade': 0.9, 'End Taper': 0.04, 'Spin (turns per bar)': 0.03,
                      'Kick Pulse': 0.06, 'Smoothing (ms)': 1.0})
    base = add_layer('SCOPE', 'Hologram Base', surface='RIM', glow=5.0, loc=(0, 0, -1.5), rot=(1.5708, 0, 0),
                     inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 2.6, 'Trails': 1, 'Amplitude': 0.12,
                             'Window (ms)': 40.0, 'Thickness': 0.02, 'End Taper': 0.0, 'Kick Pulse': 0.1,
                             'Smoothing (ms)': 1.0})
    materials.knob(_mat_of(base), 'MX Base Glow').default_value = 0.3
    _cam(mode=0, radius=12.0, height=0.3, target_z=1.6, lens=24.0, orbit_range=50.0, bars_per_orbit=16.0)


@look('COMETS', 'Comet Rings', 'The spectrum as rings, a comet running round each one: its tail and glow follow '
      'its band, so only a few rings burn hot (Ducky 3D)', 'PARTICLES')
def _comet_rings(stems):
    add_layer('COMETS', 'Comets', surface='RIM', glow=5.5, loc=(0, 0, 1.0), rot=(1.25, 0, 0),
              inputs={'Rings': 30, 'Inner Radius': 0.9, 'Spacing': 0.12, 'Points': 200, 'Curve': 1.5,
                      'Speed (turns per bar)': 0.5, 'Length': 0.3, 'Tail by Level': 0.75, 'Thickness': 0.012,
                      'Head Swell': 1.8, 'Kick Pulse': 0.05, 'Spin (turns per bar)': 0.02})
    _cam(mode=0, radius=11.0, height=2.2, target_z=1.0, lens=35.0, orbit_range=50.0, bars_per_orbit=16.0)


@look('ASCII', 'ASCII Spectrum', 'The spectrum and its history as ASCII on a CRT: each cell a character ranked by '
      'how loud it is (.:-=+*#%@), the newest row at the bottom (CGMatter)', 'FONT_DATA')
def _ascii(stems):
    add_layer('GLYPHS', 'ASCII', surface='PHOSPHOR', palette='STEEL', glow=2.2, loc=(0, 2.0, -1.45),
              inputs={'Mode': 'ASCII', 'Columns': 26, 'Mirror': True, 'Rows': 20, 'Row Step (frames)': 2.0,
                      'Cell Size': 0.29, 'Glyph Scale': 0.95, 'Swell': 0.35, 'Curve': 2.2, 'Threshold': 0.04,
                      'Direction': 'Up', 'Kick Pulse': 0.1})
    _cam(mode=0, radius=14.0, height=1.4, target_z=1.4, lens=32.0, orbit_range=26.0, bars_per_orbit=16.0)


@look('NUMBERS', 'Number Field', 'A field of digits running back from you, re-rolled on every beat: loud bands '
      'grow and glow (CGMatter)', 'LINENUMBERS_ON')
def _numbers(stems):
    add_layer('GLYPHS', 'Numbers', surface='PHOSPHOR', palette='MOON', glow=2.4, loc=(0, -2.0, -1.5),
              inputs={'Mode': 'Random Digits', 'Columns': 22, 'Mirror': True, 'Rows': 40,
                      'Row Step (frames)': 1.5, 'Cell Size': 0.34, 'Glyph Scale': 0.9, 'Swell': 0.6, 'Curve': 1.2,
                      'Threshold': 0.08, 'Direction': 'Back', 'Kick Pulse': 0.15})
    _cam(mode=0, radius=10.0, height=2.6, target_z=-0.6, lens=28.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('SIGIL', 'Chrome Sigil', 'The waveform walked as mirrored tribal strokes in liquid chrome, curling and '
      'hooking with the sound, a thin neon ring behind (Y2K)', 'GREASEPENCIL')
def _sigil(stems):
    add_layer('SIGIL', 'Sigil', surface='CHROME', glow=1.6, loc=(0, 0, 1.0),
              inputs={'Symmetry': 'Mirror', 'Strokes': 5, 'Points': 56, 'Span': 2.0, 'Length': 2.4, 'Curl': 80.0,
                      'Hook': 70.0, 'Waveform Bend': 110.0, 'Window (ms)': 160.0, 'Smoothing (ms)': 2.0,
                      'Echoes': 3, 'Echo Step (frames)': 2.0, 'Echo Spacing': 0.4, 'Echo Fade': 0.8,
                      'Thickness': 0.045, 'Thickness by Level': 0.3, 'Kick Pulse': 0.1})
    ring = add_layer('SCOPE', 'Sigil Ring', glow=6.0, loc=(0, 1.2, 1.0),
                     inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 2.7, 'Trails': 1, 'Amplitude': 0.06,
                             'Window (ms)': 30.0, 'Thickness': 0.008, 'End Taper': 0.0, 'Kick Pulse': 0.04,
                             'Smoothing (ms)': 1.0})
    materials.knob(_mat_of(ring), 'MX Base Glow').default_value = 0.5
    _cam(mode=0, radius=22.0, height=1.0, target_z=1.0, lens=85.0, orbit_range=24.0, bars_per_orbit=16.0)


@look('THORN_HALO', 'Thorn Halo', 'The spectrum as a chrome halo of needle thorns, every other one shorter, older '
      'halos inside, their tips catching the light (Y2K)', 'LIGHT_SUN')
def _thorn_halo(stems):
    add_layer('THORNS', 'Thorn Halo', surface='CHROME', glow=2.2, loc=(0, 0, 1.0),
              inputs={'Thorns': 44, 'Mirror': True, 'Radius': 1.5, 'Length': 1.7, 'Alternate': 0.45,
                      'Width': 0.07, 'Curve': 1.4, 'Rings': 4, 'Ring Step (frames)': 3.0, 'Shrink': 0.14,
                      'Kick Pulse': 0.08, 'Spin (turns per bar)': 0.0})
    ring = add_layer('SCOPE', 'Halo Ring', glow=6.0, loc=(0, 0.05, 1.0),
                     inputs={'Shape': 'Ring', 'Points': 360, 'Radius': 1.42, 'Trails': 1, 'Amplitude': 0.04,
                             'Window (ms)': 30.0, 'Thickness': 0.012, 'End Taper': 0.0, 'Kick Pulse': 0.1,
                             'Smoothing (ms)': 1.0})
    materials.knob(_mat_of(ring), 'MX Base Glow').default_value = 0.6
    _cam(mode=0, radius=20.0, height=1.0, target_z=1.0, lens=80.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('CANDLES', 'Candle Choir', 'Rows of candles stepping back like ledges, one band each: their flames grow, '
      'brighten and flicker with the song, the kick lifting them all (XVNI)', 'LIGHT_POINT')
def _candles(stems):
    lay = add_layer('CANDLES', 'Candles', palette='GOLD', glow=4.5, loc=(0, 0.6, -1.6),
                    inputs={'Columns': 11, 'Mirror': True, 'Rows': 3, 'Spacing': 0.5, 'Row Spacing': 0.85,
                            'Row Rise': 0.45, 'Candle Height': 0.55, 'Height Variation': 0.55,
                            'Candle Radius': 0.06, 'Curve': 1.1, 'Flame Size': 0.22, 'Flame by Level': 1.5,
                            'Flicker': 0.3, 'Row Delay (frames)': 1.5, 'Kick Pulse': 0.3})
    mat = _mat_of(lay)
    materials.knob(mat, 'MX Base Glow').default_value = 0.45
    materials.knob(mat, 'MX Gamma').default_value = 1.3
    _cam(mode=0, radius=9.0, height=0.5, target_z=-0.7, lens=40.0, orbit_range=40.0, bars_per_orbit=16.0,
         dof=True, fstop=2.2)


@look('STIPPLE', 'Blood Stipple', 'The spectrum\'s history as a stippled field in a black, blood-red and white '
      'tritone, one thin red line for the live waveform (wo1fs)', 'SNAP_VERTEX')
def _stipple(stems):
    from . import balls
    lay = add_layer('SPECTRUM', 'Stipple', surface='TRITONE', glow=1.7, loc=(0, -4.0, -1.45),
                    inputs={'Mode': 'Terrain', 'Rows': 52, 'Columns': 48, 'Depth': 18.0, 'Width': 17.0,
                            'Height': 2.4, 'Mirror': True, 'Curve': 1.8, 'Fade': 0.5, 'Kick Pulse': 0.06})
    balls.set_balls(lay, on=True, motion='Pulse', react='Kick', spacing=0.17, amount=0.35, look='Grid')
    bm = balls.balls_mod(lay)
    if bm is not None:
        try:
            set_input(bm, 'Ball Size', 0.5)
        except Exception as e:
            print('Mixxer stipple:', e)
    add_layer('SCOPE', 'Live Line', palette='BLOOD', glow=3.0, loc=(0, -4.6, 0.6),
              inputs={'Shape': 'Line', 'Points': 600, 'Width': 17.0, 'Trails': 1, 'Amplitude': 0.9,
                      'Window (ms)': 60.0, 'Thickness': 0.007, 'End Taper': 0.15, 'Smoothing (ms)': 0.8,
                      'Kick Pulse': 0.0})
    _cam(mode=0, radius=15.0, height=7.5, target_z=-1.0, lens=34.0, orbit_range=30.0, bars_per_orbit=16.0)


@look('PHOSPHOR', 'Phosphor Scope', 'Left against right on a dying CRT: a thin, dull green trace with its '
      'persistence trailing back, scan lines across it (wo1fs)', 'FORCE_MAGNETIC')
def _phosphor(stems):
    add_layer('XY', 'Phosphor', surface='PHOSPHOR', palette='SICK', glow=1.9, loc=(0, 0, 0.6),
              inputs={'Source': 'Mix (stereo)', 'Mode': 'XY', 'Points': 900, 'Window (ms)': 26.0, 'Scale': 2.4,
                      'Depth': 0.0, 'Smoothing (ms)': 3.0, 'Trails': 8, 'Trail Step (frames)': 1.0,
                      'Trail Spacing': 0.18, 'Trail Fade': 0.88, 'Thickness': 0.007, 'Twist (turns)': 0.0,
                      'Spin (turns per bar)': 0.0, 'Kick Pulse': 0.08})
    _cam(mode=1, radius=8.0, height=0.6, target_z=0.6, lens=40.0)


CAM_BAND.update({'HOLO_STACK': (-10, 60), 'COMETS': (5, 75), 'ASCII': (-5, 35), 'NUMBERS': (15, 60),
                 'SIGIL': (-10, 35), 'THORN_HALO': (-10, 40), 'CANDLES': (-5, 35), 'STIPPLE': (15, 60),
                 'PHOSPHOR': (-10, 40)})
CAM_FRONT.update({'ASCII': 50, 'SIGIL': 60, 'THORN_HALO': 70, 'PHOSPHOR': 60})
# the Looks panel's sections
LOOK_GROUPS = [('Mixxer', [k for k in LOOKS if k not in ('HOLO_STACK', 'COMETS', 'ASCII', 'NUMBERS', 'SIGIL',
                                                        'THORN_HALO', 'CANDLES', 'STIPPLE', 'PHOSPHOR')]),
               ('Max Hay', ['HOLO_STACK']), ('Ducky 3D', ['COMETS']), ('CGMatter', ['ASCII', 'NUMBERS']),
               ('Y2K', ['SIGIL', 'THORN_HALO']), ('XVNI', ['CANDLES']), ('wo1fs', ['STIPPLE', 'PHOSPHOR'])]


def broken_layers():
    """Visualizers an older Mixxer emptied (its node group rebuilt without carrying the inputs over, which zeroes
    them all): every Mixxer visualizer has a material, so a missing one gives them away."""
    objs = list(layer_objects())
    c = bpy.data.collections.get('MX_Env')
    if c is not None:
        objs += [o for o in c.objects if o.get('mx_style')]
    out = []
    for o in objs:
        m = viz_mod(o)
        if m is None:
            continue
        try:
            if get_input(m, 'Material') is None:
                out.append(o)
        except Exception:
            pass
    return out


def repair_broken(scene=None):
    """Rebuild the Look (and the set) if their visualizers were emptied; returns how many were broken."""
    sc = scene or bpy.context.scene
    bad = broken_layers()
    if not bad:
        return 0
    n = len(bad)
    look_bad = any(not o.get('mx_env') for o in bad)
    env_bad = any(o.get('mx_env') for o in bad)
    del bad                                     # the rebuilds below remove these objects
    if look_bad:
        key = sc.get('mx_look', '')
        apply_look(key if key in LOOKS else 'RIBBONS')
    if env_bad and sc.get('mx_env'):
        from . import envs
        envs.apply_env(sc['mx_env'])
    rewire_all()
    print('Mixxer: rebuilt %d visualizer(s) an older version had emptied' % n)
    return n


def apply_look(key, replace=True):
    if replace:
        clear_layers()
    song_stems = set()
    for o in ('MX_DATA_Wave',):
        ob = bpy.data.objects.get(o)
        if ob is not None:
            song_stems = {a.name[5:] for a in ob.data.attributes if a.name.startswith('wave_')}
    LOOKS[key][3](song_stems)
    bpy.context.scene['mx_look'] = key
    from .. import bake
    bake.tidy_data()                            # (v56: a Look's source meshes are read, never seen)


# v26: the artists' patterns, tunnels and repeats (looks_v26.py adds its kinds, Looks and sections to the above)
from . import looks_v26  # noqa: E402,F401

# v27: the Looks from the artists' skills (looks_v27a..d.py add their kinds, Looks and sections to the above)
from . import looks_v27a, looks_v27b, looks_v27c, looks_v27d  # noqa: E402,F401
# v28: Ducky 3D's techniques, each the whole preset on its own (looks_v28a..c.py)
from . import looks_v28a, looks_v28b, looks_v28c  # noqa: E402,F401
# v29: tunnels whose light the music drives down them, and lights from within (looks_v29a..c.py)
from . import looks_v29a, looks_v29b, looks_v29c  # noqa: E402,F401
# v30: more of Ducky 3D's tutorials (looks_v30.py)
from . import looks_v30  # noqa: E402,F401
# v31: the round-4 variants that are Looks of their own (looks_v31.py)
from . import looks_v31  # noqa: E402,F401
from . import looks_v32  # noqa: E402,F401  (v32: the round-5 fusions)
from . import looks_v33  # noqa: E402,F401  (v33: the round-6 variants, the wo1fs places, the artists' tutorials)
from . import looks_v33b  # noqa: E402,F401  (v33 wave 2: more wo1fs places, Iago Mota, Bad Normals, MTR)
from . import looks_v34  # noqa: E402,F401  (v34: the corona tunnel, the radar scope)
from . import looks_v35  # noqa: E402,F401  (v35: Neb Motion, Cinematic Cookie, Eduard_ov, Max Hay, XVNI, CGMatter)
from . import looks_v36  # noqa: E402,F401  (v36: Cinematic Cookie's shots, the door grid)
from . import looks_v37  # noqa: E402,F401  (v37: Cloud Light, Bad Normals' shots)
from . import looks_v38  # noqa: E402,F401  (v38: the fractal tiles, the hologram corners)
from . import looks_v43  # noqa: E402,F401  (v43: the Fusion Blends)
from . import looks_v44  # noqa: E402,F401  (v44: two more Fusion Blends, the Song Machines)
from . import looks_v45  # noqa: E402,F401  (v45: five more Song Machines, a variant of each of the four kept)
from . import looks_v46  # noqa: E402,F401  (v46: four more Song Machines, a variant of each of the six kept)
from . import looks_v47  # noqa: E402,F401  (v47: four beat-locked Song Machines, beat variants of two kept)
from . import looks_v48  # noqa: E402,F401  (v48: five more Song Machines, every move from the beat)
from . import looks_v49  # noqa: E402,F401  (v49: five more Song Machines on the song's grid, two beat Harmonographs)
from . import looks_v50  # noqa: E402,F401  (v50: Modular - the Cloner's and the Screen's patches)
from . import looks_v51  # noqa: E402,F401  (v51: Modular 2 - four more of each)
from . import looks_v52  # noqa: E402,F401  (v52: Modular 3 - six Screen pictures, the Cloner's Line)
from . import looks_v53  # noqa: E402,F401  (v53: Modular 4 - six Screen pictures, the Cloner's wire mesh)
from . import looks_v54  # noqa: E402,F401  (v54: Modular 5 - techniques: Chaos, Automaton, the Screen's time slip)

# v28: the Looks the user dropped from the panel in the v27 review (still there for the presets and files that use
# them: Kaleidoscope Cube and Ring Wells are presets of their own now)
DROPPED = ('SPARK_ORB', 'KALEIDO_CUBE', 'RING_WELLS')
for _t, _keys in LOOK_GROUPS:
    for _k in DROPPED:
        if _k in _keys:
            _keys.remove(_k)
LOOK_GROUPS[:] = [(_t, _keys) for _t, _keys in LOOK_GROUPS if _keys]
