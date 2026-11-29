"""
kinetic.ui - operators, settings and the 3D Viewport sidebar tab "Kinetic".

Animations, materials, lights and effects only. Camera moves are not part of Kinetic (they belong to the separate
camera-shot tools); the previews just use a plain camera to show the effect.
"""
import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

from . import (core, fx as FX, motion as MO, preview as PV, sanctus as S, weather as WE, world as WD, scatter as SC,
               materials as MT, geofx as GF, looks as LK, surface as SF, vegetation as VG, paint as PT)

MOTION_ITEMS = [
    ('TURNTABLE', 'Turntable', 'Full turns, seamless loop (Linear)'),
    ('SPIN', 'Spin', 'Turn by Amount degrees with the timing preset'),
    ('FLOAT', 'Showcase Float', 'Quarter turn while floating up and down'),
    ('BOB', 'Bob', 'Up / down float, seamless loop (Amount = height in m)'),
    ('SWING', 'Swing', 'Pendulum rock, seamless loop (Amount = degrees)'),
    ('POP_IN', 'Pop In', 'Scale 0 -> 1 (Overshoot by default)'),
    ('POP_OUT', 'Pop Out', 'Scale 1 -> 0'),
    ('DROP_IN', 'Drop In', 'Falls from Amount metres and bounces'),
    ('SLIDE_IN', 'Slide In', 'Slides in along the axis from Amount metres away'),
    ('PULSE', 'Pulse', 'Breathing scale, seamless loop (Amount = 0.05 is 5 %)'),
    ('SHAKE', 'Rumble', 'Engine / impact shake noise (Amount = metres)'),
]
LIGHT_ITEMS = [
    ('FLICKER', 'Flicker', 'Random flicker on the energy'), ('PULSE', 'Pulse', 'Breathing energy, seamless'),
    ('STROBE', 'Strobe', 'Double-flash warning strobe, seamless'), ('BEACON', 'Rotating Beacon', 'Spin the light round Z'),
    ('FADE_IN', 'Fade In', 'Energy 0 -> current'), ('COLOR', 'Color Cycle', 'Hue cycle, seamless'),
]
PALETTE_ITEMS = [(k, k.title(), ' -> '.join('#%02x%02x%02x' % tuple(int(c * 255) for c in col) for col in v))
                 for k, v in MO.PALETTES.items()]
GROW_ITEMS = [('moss', 'Moss cushions', 'Soft moss cushions that swell where the Overgrowth effect has reached'),
              ('grass', 'Grass tufts', 'Grass tufts on up-facing surfaces, growing with the Overgrowth effect'),
              ('mud', 'Mud clumps', 'Lumps of mud inside the Mud Rise line'),
              ('splash', 'Mud splashes', 'Rounded lumps of thrown mud in a band just above the Mud Rise line'),
              ('drops', 'Water droplets', 'Clear 3D water droplets beaded over the subject (Progress = how many; Cycles '
                                          'refracts them)')]
SURFACE_ITEMS = [(k, v[0], v[1]) for k, v in SF.LOOKS.items()]
VEG_ITEMS = [('WILD', 'Wild meadow', 'All the 3D tussocks from your vegetation folder, short to tall'),
             ('GREEN', 'Green tussocks', 'The green tussocks only'),
             ('DRY', 'Dry field', 'The tussocks in the dry straw material plus dry crossed cards')]
FX_TARGETS = [('AUTO', 'Effect default', 'All materials, paint or lenses, as the effect prefers'),
              ('ALL', 'All materials', ''), ('PAINT', 'Painted materials', ''), ('LIGHTS', 'Lenses / lights', ''),
              ('ACTIVE', 'Active material only', '')]
AXIS_ITEMS = [('X', 'X', ''), ('Y', 'Y', ''), ('Z', 'Z', '')]
FORWARD_ITEMS = [('+X', '+X', ''), ('-X', '-X', ''), ('+Y', '+Y', ''), ('-Y', '-Y', '')]
FWD = {'+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0)}
RAIN_ITEMS = [('drizzle', 'Drizzle', 'Light rain: small rings, a thin film'),
              ('steady', 'Steady', 'Steady rain: rings, moving water, a full film'),
              ('downpour', 'Downpour', 'Heavy rain: dense rings, flowing water, deep film')]
TRACK_ITEMS = [('TYRE', 'Tyre ruts', 'Wheeled machine: chevron tyre lugs'), ('CRAWLER', 'Crawler ruts', 'Tracked machine: bar treads'),
               ('NONE', 'No ruts', 'Just the mud: lumps, clods, pebbles, crust and puddles')]
BALL_ITEMS = [('DROP', 'Drop in', 'The balls fall in, bottom layers first'),
              ('MICRO', 'Micro drop', 'Tiny balls, spaced out, falling in (ignores Spacing)'),
              ('TWIST', 'Twist', 'Starts twisted round the vertical axis and untwists into the subject'),
              ('SPIRAL', 'Spiral', 'A corkscrew funnel that unwinds and settles into the subject'),
              ('WRING', 'Wring', 'Wrung round its length like a towel, then let go (loops)'),
              ('BLACKHOLE', 'Black hole', 'Unpacks out of a single point it was sucked into, spiralling'),
              ('STRETCH', 'Stretch', 'Pulled out sideways into streaks, snaps back with a wobble (loops)'),
              ('WAVE', 'Wave', 'A wave runs along it, lifting and swelling the balls (loops)'),
              ('EXPLODE', 'Exploded view', 'Every part moves out along its own line and back (loops)'),
              ('GLITCH', 'Glitch blocks', 'Blocks of balls jump about in steps and blink, then lock back (loops)'),
              ('SLICE', 'Slice glitch', 'Horizontal slices shear sideways in steps, then realign (loops)'),
              ('BURST', 'Burst', 'Bursts outward and pulls back together (loops)'),
              ('SWELL', 'Swell', 'Dots swell into balls as a front runs along the front axis'),
              # round 5: random motions, any length (their timed inputs run per second)
              ('POPCORN', 'Popcorn (random)', 'Balls pop out at random moments, hang and drop back, more and more '
                                              'of them, then all settle'),
              ('SWARM', 'Swarm (random)', 'Leaves as a flock that circles the subject on its own noisy paths, then '
                                          'comes back together'),
              ('SCRAMBLE', 'Scramble (random)', 'Balls swap places with random others (the colours shuffle), then '
                                                'sort themselves back'),
              ('CHAOS', 'Chaos current (random)', 'Carried off by a drifting noise current and brought back'),
              ('CHUNKS', 'Random chunks', 'Random chunks break off, tumble out and fit back'),
              ('JITTER', 'Jitter (random)', 'Every ball hops to random spots in steps'),
              ('RAIN', 'Rain in (random)', 'Rains into place ball by ball, in random order'),
              # round 6: wind simulations (Simulation Zone, play from the start frame, no loop, ~11 s)
              ('WIND_GUST', 'Wind: gust (sim)', 'A gust sweeps across and tears the balls off front to back; they '
                                                'tumble and fall downwind and roll to a stop'),
              ('WIND_TAFFY_WIND', 'Wind: taffy (sim)', 'Soft hold, strong turbulence: the subject streams out like '
                                                       'fraying taffy before it lets go and falls'),
              ('WIND_WHIRL', 'Wind: whirlwind (sim)', 'A whirlwind lifts the balls into a spinning column, dies down, '
                                                      'and they rain down in a ring'),
              ('WIND_BREEZE', 'Wind: breeze (sim)', 'A turbulent breeze shimmers the subject and peels it away from '
                                                    'the top down; the balls drift down slowly'),
              ('WIND_SHEAR', 'Wind: shear (sim)', 'Wind that gets stronger with height: the top streams away first, '
                                                  'the bottom last')]
PAINT_ITEMS = [(k, v['label'], v.get('note', '')) for k, v in PT.BRANDS.items()] + [
    ('CUSTOM', 'Custom colour', 'Your own colour (the Custom swatch)')]
FINISH_ITEMS = [(k, v['label'], '') for k, v in PT.FINISHES.items()]
SMART_ITEMS = [('worn', 'Worn', 'Chipped edges, fine scratches, grime in the crevices, settled dust, smudged roughness'),
               ('dusty', 'Dusty', 'Dust on every top surface and in the corners, a little edge wear'),
               ('crevice_rust', 'Crevice rust', 'Rust and dirt creeping out of the crevices'),
               ('grime', 'Grime', 'Dirt in the crevices and smudged roughness')]
STROBE_ITEMS = [('quad', 'Quad flash', ''), ('triple', 'Triple flash', ''), ('double', 'Double flash', ''), ('single', 'Single', '')]


_ENUM_CACHE = {}


def _sanctus_inputs(self, context):
    out = _sanctus_inputs_raw(context)
    _ENUM_CACHE['sanctus'] = out          # Blender needs the strings kept alive
    return out


def _sanctus_inputs_raw(context):
    items = [('NONE', '(no Sanctus group)', '')]
    ob = context.object
    m = ob.active_material if ob else None
    if m is None or not m.use_nodes:
        return items
    node = S.main_node(m)
    if node is None:
        return items
    out = []
    for i, s in enumerate(node.inputs):
        if s.type in ('VALUE', 'INT') and not s.is_linked or (s.is_linked and s.links[0].from_node.bl_idname == 'ShaderNodeValue'):
            out.append((f'{i}', s.name, f'{node.node_tree.name} input {i}'))
    return out or items


def _look_items(self, context):
    return LK.items()


def _fx_patterns(self, context):
    pats = FX.FX.get(self.effect, {}).get('patterns')
    items = [(p, n, d) for p, n, d in FX.pattern_items(self.effect)] if pats else [('DEFAULT', 'Default', 'This effect has one pattern')]
    _ENUM_CACHE['fx_patterns'] = items
    return items


class KineticSettings(bpy.types.PropertyGroup):
    start: IntProperty(name='Start', default=1)
    duration: IntProperty(name='Frames', default=90, min=2)
    preset: EnumProperty(name='Timing', items=core.PRESET_ITEMS, default='hard_s')
    strength: IntProperty(name='Strength', default=2, min=1, max=3)
    whole_collection: BoolProperty(name='Whole collection', default=True,
                                   description="Use every object in the active object's collection (a whole machine)")
    forward: EnumProperty(name='Front', items=FORWARD_ITEMS, default='+X', description="The subject's front direction")
    # motion
    motion: EnumProperty(name='Motion', items=MOTION_ITEMS, default='TURNTABLE')
    amount: FloatProperty(name='Amount', default=1.0)
    axis: EnumProperty(name='Axis', items=AXIS_ITEMS, default='Z')
    # effects
    effect: EnumProperty(name='Effect', items=FX.FX_ITEMS)
    fx_pattern: EnumProperty(name='Pattern', items=_fx_patterns,
                             description='How the effect travels over the subject (sweep, radial, rings, cells, blocks ...)')
    fx_target: EnumProperty(name='Materials', items=FX_TARGETS, default='AUTO')
    key_progress: BoolProperty(name='Keyframe progress', default=True)
    p0: FloatProperty(name='From', default=0.0, min=0.0, max=1.0)
    p1: FloatProperty(name='To', default=1.0, min=0.0, max=1.0)
    look: EnumProperty(name='Look', items=_look_items,
                       description='A look you kept in the review rounds: effect, pattern, colours and timing in one click')
    grow_kind: EnumProperty(name='Grow', items=GROW_ITEMS, default='moss')
    grow_density: FloatProperty(name='Density', default=220.0, min=1.0, description='Pieces per square metre at full growth')
    grow_size: FloatProperty(name='Size', default=1.0, min=0.05, max=10.0)
    grow_crevice: FloatProperty(name='Crevice', default=0.0, min=0.0, max=1.0,
                                description='Keep the growth in the corners, gaps and pockets where dirt collects '
                                            '(1 = only there, nothing on open, smooth panels)')
    # lights
    light: EnumProperty(name='Light FX', items=LIGHT_ITEMS, default='FLICKER')
    rate: FloatProperty(name='Rate', default=1.2, min=0.01, description='Flashes / turns per second')
    beacon_haze: BoolProperty(name='Haze', default=False, description='Thin haze round the subject so the beams show (EEVEE volumetrics)')
    beacon_spill: FloatProperty(name='Spill', default=0.25, min=0.0, max=1.0,
                                description='How much light the beams throw on the machine and floor (1 = full). The beams '
                                            'keep their strength in haze, so a low spill gives bright beams without '
                                            'blowing out the paint')
    strobe_pattern: EnumProperty(name='Flash', items=STROBE_ITEMS, default='quad')
    palette: EnumProperty(name='Palette', items=PALETTE_ITEMS, default='sunset')
    palette_period: IntProperty(name='Loop', default=90, min=2, description='Frames for one trip through the palette')
    palette_hold: FloatProperty(name='Hold', default=0.25, min=0.0, max=0.95,
                                description='Part of each step spent holding a colour before blending to the next')
    # weather / sky
    rain_count: IntProperty(name='Drops', default=4000, min=50, max=500000)
    rain_wind: FloatProperty(name='Wind', default=0.4, description='Sideways drift in m/s (along X)')
    rain_margin: FloatProperty(name='Margin', default=2.0, min=0.0, description='Rain this far round the subject (m)')
    rain_splashes: IntProperty(name='Splashes', default=600, min=0)
    rain_soak: BoolProperty(name='Soak the subject', default=True,
                            description='Also wrap the subject with Wet Down (drops and rivulets building up)')
    rain_storm: BoolProperty(name='Lightning', default=False, description='Two lightning strikes during the clip')
    sky_from: FloatProperty(name='From', default=16.0, min=0.0, max=24.0, description='Hour of the day at the start')
    sky_to: FloatProperty(name='To', default=17.6, min=0.0, max=24.0, description='Hour of the day at the end')
    sky_sun: FloatProperty(name='Sun', default=7.0, min=0.0, description='Sun lamp strength at full daylight')
    sky_light: FloatProperty(name='Sky light', default=0.07, min=0.0,
                             description='How much the sky itself lights the scene. The Sanctus sky is very bright: '
                                         'around 0.05-0.1 the sun lamp leads and the sky is soft fill')
    sky_bg: FloatProperty(name='Sky look', default=0.6, min=0.0, description='Brightness of the sky as the camera sees it')
    floor_wet: FloatProperty(name='Wet', default=0.6, min=0.0, max=1.0)
    floor_puddles: FloatProperty(name='Puddles', default=0.45, min=0.0, max=1.0)
    floor_ruts: BoolProperty(name='Ruts', default=True, description='Two tyre / track ruts along X through the 3D cursor')
    rain_preset: EnumProperty(name='Rain', items=RAIN_ITEMS, default='steady')
    rain_coat_puddles: FloatProperty(name='Puddles', default=0.4, min=0.0, max=1.0,
                                     description='Patches that turn into standing water (mirror and strong ripples)')
    rain_coat_scale: FloatProperty(name='Ring size', default=4.0, min=0.1, max=100.0,
                                   description='Rain Shader scale: higher = smaller, denser rings and drops')
    mud_tracks: EnumProperty(name='Ruts', items=TRACK_ITEMS, default='TYRE')
    mud_size: FloatProperty(name='Size', default=24.0, min=2.0, max=200.0, description='Width of the ground in metres')
    mud_rain: BoolProperty(name='Rain rings', default=False, description='Rain rings on the puddles')
    sky_loop: BoolProperty(name='Full day loop', default=False,
                           description='Run the whole day, night to night, so the last frame runs into the first '
                                       '(From / To are ignored); a faint moon lights the night')
    cloud_detail: FloatProperty(name='Cloud detail', default=0.0, min=0.0, max=15.0,
                                description='More noise octaves in the clouds (0 = the library default, 10-13 = wispy)')
    # sanctus
    sanctus_name: StringProperty(name='Material', default='rusty_metal', description='Sanctus stem, e.g. rusty_metal, painted_metal, led_pulse')
    sanctus_preset: IntProperty(name='Preset', default=1, min=1)
    sanctus_input: EnumProperty(name='Input', items=_sanctus_inputs)
    s_from: FloatProperty(name='From', default=0.0)
    s_to: FloatProperty(name='To', default=1.0)
    time_scale: FloatProperty(name='Speed', default=1.0)
    step_every: IntProperty(name='Every', default=2, min=1)
    # property animation
    prop_name: StringProperty(name='Property', default='', description='Custom property on the active object, e.g. tower, main, lift')
    prop_from: FloatProperty(name='From', default=0.0)
    prop_to: FloatProperty(name='To', default=1.0)
    # geometry fx
    ball_mode: EnumProperty(name='Ball Action', items=BALL_ITEMS, default='DROP')
    ball_spacing: FloatProperty(name='Spacing', default=0.05, min=0.01, max=1.0, unit='LENGTH',
                                description='Grid spacing = ball size. Small machines 0.03-0.05 m')
    ball_seed: IntProperty(name='Seed', default=3, min=0, description='Another random take of the random motions')
    ball_random: BoolProperty(name='Random stretch', default=False,
                              description='Stretch: every ball on its own timing and reach instead of all together')
    fly_count: IntProperty(name='Fireflies', default=220, min=1, max=20000)
    glow_color: bpy.props.FloatVectorProperty(name='Glow', subtype='COLOR', size=3, min=0.0, max=1.0, default=(1.0, 0.45, 0.08))
    glow_strength: FloatProperty(name='Strength', default=5.0, min=0.0)
    smart_preset: EnumProperty(name='Wear', items=SMART_ITEMS, default='worn')
    # surface looks (round 4)
    surface_look: EnumProperty(name='Surface', items=SURFACE_ITEMS, default='sun_faded')
    surface_amount: FloatProperty(name='Amount', default=1.0, min=0.0, max=3.0,
                                  description='1 = the look as reviewed; less or more of it')
    surface_snow3d: BoolProperty(name='3D snow + icicles', default=True,
                                 description='Snow looks: also lay real 3D snow on the tops (and icicles for Snow)')
    # vegetation (round 4)
    veg_kind: EnumProperty(name='Plants', items=VEG_ITEMS, default='WILD')
    veg_density: FloatProperty(name='Density', default=7.0, min=0.1, max=200.0,
                               description='Tussocks per square metre at the thickest (against the subject)')
    veg_radius: FloatProperty(name='Radius', default=0.0, min=0.0, max=500.0, unit='LENGTH',
                              description='How far the grass reaches (0 = about twice the subject)')
    veg_blades: FloatProperty(name='Blades', default=60.0, min=0.0, max=1000.0,
                              description='Blade cards per square metre filling in between the tussocks (0 = none)')
    veg_wind: FloatProperty(name='Wind', default=0.06, min=0.0, max=1.0,
                            description='How far the grass sways (radians); the sway loops over the frame range')
    # machine splashes (round 4)
    splash_density: FloatProperty(name='Splashes', default=40.0, min=1.0, max=1000.0,
                                  description='Splashes per square metre per second on the up-facing surfaces')
    splash_size: FloatProperty(name='Size', default=0.08, min=0.005, max=1.0, unit='LENGTH',
                               description='Radius of a splash crown')
    splash_flat: BoolProperty(name='Flat, large surfaces only', default=True,
                              description='Splash only on faces that are flat or nearly flat and part of a large enough '
                                          'surface (hood, roof, steps, track tops): none on piston rods, rails or '
                                          'small parts, none on tilted faces')
    splash_min_area: FloatProperty(name='Min area', default=0.035, min=0.0, max=10.0, precision=3,
                                   description='Smallest flat surface (square metres) that gets splashes: a piston rod '
                                               'or a bolt head is far smaller than this')
    splash_min_up: FloatProperty(name='Flatness', default=0.92, min=0.0, max=1.0,
                                 description='How flat a face must be (1 = level only, 0.92 = up to about 23 degrees)')
    # mist (round 6)
    mist_density: FloatProperty(name='Density', default=0.12, min=0.0, max=5.0,
                                description='Mist density at the ground (EEVEE volumetrics, Cycles)')
    mist_height: FloatProperty(name='Height', default=2.4, min=0.1, max=100.0, unit='LENGTH',
                               description='The mist thins out to nothing by this height')
    # paint jobs (round 5)
    paint_brand: EnumProperty(name='Paint', items=PAINT_ITEMS, default='kubota')
    paint_finish: EnumProperty(name='Finish', items=FINISH_ITEMS, default='factory')
    paint_custom: bpy.props.FloatVectorProperty(name='Custom', subtype='COLOR_GAMMA', size=3, min=0.0, max=1.0,
                                                default=(0.87, 0.35, 0.11))
    paint_hide_logos: BoolProperty(name='Hide brand logos', default=True,
                                   description="Hide the decals that carry a brand's logo or name (a Kubota badge on "
                                               "a Cat-yellow machine reads wrong)")
    # preview
    preview_res: EnumProperty(name='Size', items=[('1280x720', '1280 x 720', ''), ('960x540', '960 x 540', ''),
                                                    ('1920x1080', '1920 x 1080', '')], default='1280x720')
    preview_samples: IntProperty(name='Samples', default=12, min=1, max=256)


def _settings(context):
    return context.scene.kinetic


def _targets(context, s):
    objs = list(context.selected_objects)
    ob = context.object
    if s.whole_collection and ob is not None:
        c = ob.users_collection[0] if ob.users_collection else None
        # climb to the top-level collection under the scene (the machine collection)
        top = c
        parents = {ch: p for p in bpy.data.collections for ch in p.children}
        while top is not None and top in parents and parents[top] is not None:
            top = parents[top]
        if top is not None and top is not context.scene.collection:
            objs = list(top.all_objects)
    return objs


def _frames(s):
    return s.start, s.start + s.duration - 1


class KIN_OT_motion(bpy.types.Operator):
    bl_idname = 'kinetic.motion'
    bl_label = 'Add Motion'
    bl_description = 'Animate the selection (or its whole collection through one pivot) with the chosen motion'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _targets(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select something to animate')
            return {'CANCELLED'}
        f0, f1 = _frames(s)
        tgt = objs[0] if len(objs) == 1 else MO.pivot_for(objs, 'KIN_Pivot')
        k, a = s.motion, s.amount
        if k == 'TURNTABLE':
            MO.turntable(tgt, f0, f1, turns=a or 1.0, axis=s.axis)
        elif k == 'SPIN':
            MO.spin(tgt, a if abs(a) > 1e-6 else 90.0, f0, f1, s.axis, s.preset, s.strength)
        elif k == 'FLOAT':
            MO.showcase_float(tgt, f0, f1, height=a * 0.12 if a else 0.12)
        elif k == 'BOB':
            MO.bob(tgt, a or 0.15, period=s.duration, f0=f0, axis=s.axis)
        elif k == 'SWING':
            MO.swing(tgt, a or 8.0, period=s.duration, f0=f0, axis=s.axis)
        elif k == 'POP_IN':
            MO.pop_in(tgt, f0, s.duration, 'overshoot' if s.preset == 'hard_s' else s.preset, s.strength)
        elif k == 'POP_OUT':
            MO.pop_out(tgt, f0, s.duration, 'launch' if s.preset == 'hard_s' else s.preset, s.strength)
        elif k == 'DROP_IN':
            MO.drop_in(tgt, a or 3.0, f0, s.duration, 'bounce' if s.preset == 'hard_s' else s.preset, s.strength)
        elif k == 'SLIDE_IN':
            d = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}[s.axis]
            MO.slide_in(tgt, a or 4.0, f0, s.duration, d, 'landing' if s.preset == 'hard_s' else s.preset, s.strength)
        elif k == 'PULSE':
            MO.pulse(tgt, a or 0.05, period=s.duration, f0=f0)
        elif k == 'SHAKE':
            MO.shake(tgt, a if a < 0.5 else 0.01, 0.4, 3.0, f0, f1)
        core.set_frames(context.scene, f0, f1)
        self.report({'INFO'}, f'{k.title()} on {tgt.name}')
        return {'FINISHED'}


class KIN_OT_beacon(bpy.types.Operator):
    bl_idname = 'kinetic.beacon'
    bl_label = 'Add Rotating Beacon'
    bl_description = ('A working rotating beacon: two amber spots on a spinning holder and a lens glowing in step. '
                      'Uses the active object as the lens when it is a small mesh, otherwise stands a beacon on the 3D cursor')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        f0, f1 = _frames(s)
        ob = context.object
        lens = ob if (ob is not None and ob.type == 'MESH' and ob.select_get() and max(ob.dimensions) < 0.4) else None
        b = MO.beacon_rig(context.scene.cursor.location.copy(), lens_obj=lens, rpm=s.rate * 60.0, f0=f0, f1=f1,
                          fps=context.scene.render.fps, spill=s.beacon_spill)
        if s.beacon_haze and not core.in_song(context.scene):
            objs = [o for o in _targets(context, s) if o.type in PV.RENDERABLE] or [b['lens']]
            MO.haze(objs, only=b['spots'])
        core.set_frames(context.scene, f0, f1)
        self.report({'INFO'}, f"Beacon on {b['lens'].name} ({s.rate * 60.0:.0f} rpm)")
        return {'FINISHED'}


class KIN_OT_fx_apply(bpy.types.Operator):
    bl_idname = 'kinetic.fx_apply'
    bl_label = 'Apply Effect'
    bl_description = "Wrap the targets' materials with the effect (original shaders stay underneath) and key its progress"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = [o for o in _targets(context, s) if o.type in PV.RENDERABLE]
        if not objs:
            self.report({'WARNING'}, 'Select objects with materials')
            return {'CANCELLED'}
        names = None
        target = None
        if s.fx_target == 'ACTIVE':
            m = context.object.active_material if context.object else None
            names = [m.name] if m else []
        elif s.fx_target in ('ALL', 'PAINT', 'LIGHTS'):
            target = s.fx_target.lower()
        pattern = None if s.fx_pattern in ('', 'DEFAULT') else s.fx_pattern
        space = FX.ensure_space(objs, forward=FWD[s.forward])
        ctrl = core.ensure_control('KFX_Control', {'progress': 0.0})
        mats = FX.wrap(objs, s.effect, space=space, control=ctrl, target=target, names=names, pattern=pattern)
        if s.key_progress:
            f0, f1 = _frames(s)
            FX.key_progress(ctrl, s.preset, f0, f1, s.p0, s.p1, s.strength)
        label = FX.FX[s.effect]['label'] + (f' ({pattern})' if pattern else '')
        self.report({'INFO'}, f'{label} on {len(mats)} materials (progress: KFX_Control["progress"]; '
                              f'colours and sliders: Effect Settings)')
        return {'FINISHED'}


class KIN_OT_fx_remove(bpy.types.Operator):
    bl_idname = 'kinetic.fx_remove'
    bl_label = 'Remove Effects'
    bl_description = 'Unwrap Kinetic effects from the targets and reconnect the original shaders'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _targets(context, s)
        n = FX.unwrap(objs)
        self.report({'INFO'}, f'Removed {n} effect nodes')
        return {'FINISHED'}


class KIN_OT_grow(bpy.types.Operator):
    bl_idname = 'kinetic.grow'
    bl_label = 'Add 3D Growth'
    bl_description = ('Scatter real 3D moss, grass or mud clumps over the targets that grow with the effect progress '
                      '(use it with Overgrowth or Mud Rise)')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = [o for o in _targets(context, s) if o.type in PV.RENDERABLE]
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        space = bpy.data.objects.get('KFX_Space') or FX.ensure_space(objs, forward=FWD[s.forward])
        ctrl = core.ensure_control('KFX_Control', {'progress': 0.0})
        o = SC.scatter_grow(objs, s.grow_kind, space=space, control=ctrl, density=s.grow_density, size=s.grow_size,
                            params={'Crevice': s.grow_crevice} if s.grow_crevice > 0 else None)
        self.report({'INFO'}, f'{o.name}: grows with KFX_Control["progress"]')
        return {'FINISHED'}


class KIN_OT_light(bpy.types.Operator):
    bl_idname = 'kinetic.light'
    bl_label = 'Add Light FX'
    bl_description = 'Animate the selected lights'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        lights = [o for o in context.selected_objects if o.type == 'LIGHT']
        if not lights:
            self.report({'WARNING'}, 'Select lights')
            return {'CANCELLED'}
        f0, f1 = _frames(s)
        fps = context.scene.render.fps
        for L in lights:
            if s.light == 'FLICKER':
                MO.light_flicker(L, 0.6, 3.0, f0, f1)
            elif s.light == 'PULSE':
                MO.light_pulse(L, period=max(2, int(fps / max(s.rate, 1e-3))), f0=f0)
            elif s.light == 'STROBE':
                MO.light_strobe(L, 'double', s.rate, f0, fps)
            elif s.light == 'BEACON':
                MO.beacon_rotate(L, rpm=s.rate * 60.0, f0=f0, f1=f1, fps=fps)
            elif s.light == 'FADE_IN':
                MO.light_fade(L, 0.0, None, f0, f1, s.preset)
            elif s.light == 'COLOR':
                MO.light_color_cycle(L, period=s.duration, f0=f0)
        return {'FINISHED'}


class KIN_OT_palette(bpy.types.Operator):
    bl_idname = 'kinetic.palette'
    bl_label = 'Cycle Palette'
    bl_description = ('Loop the selected lights through a colour palette (seamless). With two or more lights each one '
                      'is offset, so they show different colours of the palette at the same time')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        lights = [o for o in context.selected_objects if o.type == 'LIGHT']
        if not lights:
            self.report({'WARNING'}, 'Select lights')
            return {'CANCELLED'}
        f0, _ = _frames(s)
        n = len(lights)
        for i, L in enumerate(sorted(lights, key=lambda o: o.name)):
            MO.light_palette_cycle(L, s.palette, period=s.palette_period, f0=f0, phase=(i / n) if n > 1 else 0.0,
                                   hold=s.palette_hold)
        self.report({'INFO'}, f'{s.palette.title()} palette on {n} light(s), {s.palette_period}-frame loop')
        return {'FINISHED'}


class KIN_OT_rain(bpy.types.Operator):
    bl_idname = 'kinetic.rain'
    bl_label = 'Add Rain Box'
    bl_description = ('A box of falling rain round the targets (or on the 3D cursor) that loops over the frame range, '
                      'with splashes on the ground; optionally soaks the subject and adds lightning')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        f0, f1 = _frames(s)
        objs = [o for o in _targets(context, s) if o.type in PV.RENDERABLE]
        if objs:
            mn, mx = PV.world_bbox(objs)
            centre = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z)
            size = (mx.x - mn.x + 2 * s.rain_margin, mx.y - mn.y + 2 * s.rain_margin, mx.z - mn.z + 3.0)
        else:
            c = context.scene.cursor.location
            centre, size = (c.x, c.y, c.z), (6.0, 6.0, 5.0)
        o = WE.rain_box(centre, size, count=s.rain_count, wind=(s.rain_wind, 0.0), splashes=s.rain_splashes,
                        loop_frames=s.duration, fps=context.scene.render.fps)
        if s.rain_soak and objs:
            space = FX.ensure_space(objs, forward=FWD[s.forward])
            ctrl = core.ensure_control('KFX_Control', {'wet': 0.0})
            FX.wrap(objs, 'wet_down', space=space, control=ctrl, prop='wet',
                    params={'Front': 0.0, 'Drops': 0.5, 'Rivulets': 0.6, 'Darken': 0.3})
            FX.key_progress(ctrl, 'landing', f0, f0 + max(2, int(s.duration * 0.66)), 0.0, 1.0, prop='wet')
        if s.rain_storm:
            WE.lightning([f0 + int(s.duration * 0.25), f0 + int(s.duration * 0.7)], energy=40000.0)
        core.set_frames(context.scene, f0, f1)
        self.report({'INFO'}, f'{o.name}: {s.rain_count} drops, loops every {s.duration} frames')
        return {'FINISHED'}


class KIN_OT_sky(bpy.types.Operator):
    bl_idname = 'kinetic.sky'
    bl_label = 'Animated Sky + Sun'
    bl_description = ('The Sanctus procedural sky as the world, its time of day animated From -> To over the frame '
                      'range, with a sun lamp that follows the sky sun (direction, colour, strength)')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        f0, f1 = _frames(s)
        for o in [o for o in bpy.data.objects if o.name.startswith('KIN_Sun') and o.type == 'LIGHT']:
            bpy.data.objects.remove(o, do_unlink=True)
        for o in [o for o in bpy.data.objects if o.name.startswith('KIN_Moon') and o.type == 'LIGHT']:
            bpy.data.objects.remove(o, do_unlink=True)
        try:
            prm = {'BG Intensity': s.sky_bg, 'Light Intensity': s.sky_light}
            if s.sky_loop:
                WD.sky_day_loop(f0, f1 - f0 + 1, sun_peak=s.sky_sun, params=prm)
            else:
                WD.sky_with_sun(s.sky_from, s.sky_to, f0, f1, preset=s.preset, strength=s.strength, sun_peak=s.sky_sun,
                                params=prm)
            if s.cloud_detail > 0:
                WD.detailed_clouds(detail=s.cloud_detail, drift=0.0 if s.sky_loop else 0.1, f0=f0, f1=f1)
        except Exception as e:
            self.report({'ERROR'}, f'Sanctus sky not available: {e}')
            return {'CANCELLED'}
        core.set_frames(context.scene, f0, f1)
        return {'FINISHED'}


class KIN_OT_mud_floor(bpy.types.Operator):
    bl_idname = 'kinetic.mud_floor'
    bl_label = 'Mud Ground on Active'
    bl_description = ('Give the active object (a ground plane) a muddy ground material: ruts along X through the 3D '
                      'cursor, pebbles, puddles in the low patches, wet shine')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        ob = context.object
        if ob is None or ob.type != 'MESH':
            self.report({'WARNING'}, 'Make a ground plane the active object')
            return {'CANCELLED'}
        c = context.scene.cursor.location
        m = MT.mud_ground(center=(c.x, c.y), heading=0.0, wet=s.floor_wet, puddles=s.floor_puddles,
                          ruts=1.0 if s.floor_ruts else 0.0)
        ob.data.materials.clear()
        ob.data.materials.append(m)
        return {'FINISHED'}


def _render_objs(context, s):
    return [o for o in _targets(context, s) if o.type in PV.RENDERABLE]


def _materials_of(objs, paint_only=False):
    out = []
    for o in objs:
        for sl in getattr(o, 'material_slots', []):
            m = sl.material
            if m is None or m in out or not m.use_nodes or m.library is not None:
                continue
            if paint_only and FX.classify(m) != 'paint':
                continue
            out.append(m)
    return out


class KIN_OT_look_apply(bpy.types.Operator):
    bl_idname = 'kinetic.look_apply'
    bl_label = 'Apply Look'
    bl_description = 'Apply a kept look (effect, pattern, colours and progress timing) to the targets over the frame range'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs or not s.look:
            self.report({'WARNING'}, 'Select the subject and pick a look')
            return {'CANCELLED'}
        f0, f1 = _frames(s)
        mats = LK.apply(s.look, objs, f0, f1, forward=FWD[s.forward])
        d = LK.get(s.look)
        try:
            s.effect = d['key']
        except Exception:
            pass
        core.set_frames(context.scene, f0, f1)
        self.report({'INFO'}, f"{d['label']} on {len(mats)} materials (fine-tune it under Effect Settings)")
        return {'FINISHED'}


class KIN_OT_rain_coat(bpy.types.Operator):
    bl_idname = 'kinetic.rain_coat'
    bl_label = 'Rain on Surfaces'
    bl_description = ("The Rain Shader as a clear water coat over the selected objects' own materials (a floor, a "
                      "machine): drops, rings and moving water in the coat, the surface underneath a little darker")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = [o for o in context.selected_objects if o.type in PV.RENDERABLE]
        mats = _materials_of(objs)
        if not mats:
            self.report({'WARNING'}, 'Select objects with node materials (a floor, the machine)')
            return {'CANCELLED'}
        done = 0
        for m in mats:
            try:
                WE.rain_coat(m, s.rain_preset, scale=s.rain_coat_scale, puddles=s.rain_coat_puddles)
                done += 1
            except Exception as e:
                self.report({'WARNING'}, f'{m.name}: {e}')
        self.report({'INFO'}, f'{s.rain_preset.title()} rain coat on {done} materials')
        return {'FINISHED'}


class KIN_OT_mud_ground2(bpy.types.Operator):
    bl_idname = 'kinetic.mud_ground2'
    bl_label = 'Add Mud Ground'
    bl_description = ('A displaced mud ground under the targets (or the 3D cursor): wandering tyre or crawler ruts with '
                      'tread and berms, clods, pebbles, cracked crust and puddles that fill flat. The ruts are real '
                      'geometry; the ground stays flat under the machine')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        f = FWD[s.forward]
        heading = math.atan2(f[1], f[0])
        foot = None
        if objs:
            mn, mx = PV.world_bbox(objs)
            centre = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2)
            ext = (mx - mn)
            half_l, half_w = (ext.x / 2, ext.y / 2) if abs(f[0]) > 0 else (ext.y / 2, ext.x / 2)
            foot = (0.0, half_l, half_w)
        else:
            c = context.scene.cursor.location
            centre = (c.x, c.y)
        tracks = {'TYRE': MT.TRACKS_TYRE, 'CRAWLER': MT.TRACKS_CRAWLER, 'NONE': []}[s.mud_tracks]
        g = MT.ground_mesh(centre, size=s.mud_size, segments=int(min(1400, max(200, s.mud_size * 40))), hide=())
        MT.mud_ground_v2(center=centre, heading=heading, footprint=foot, tracks=tracks, wet=s.floor_wet,
                         puddles=s.floor_puddles, rain=1.0 if s.mud_rain else 0.0, ground=g,
                         fade=(s.mud_size * 0.32, s.mud_size * 0.5))
        self.report({'INFO'}, f'{g.name}: displaced mud ground ({s.mud_tracks.lower()}). Puddle level: KIN_Puddles node')
        return {'FINISHED'}


class KIN_OT_strobe_beacon(bpy.types.Operator):
    bl_idname = 'kinetic.strobe_beacon'
    bl_label = 'Add Strobe Beacon'
    bl_description = 'A compact LED strobe beacon on the 3D cursor that flashes in bursts (no spinning beam)'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        f0, f1 = _frames(s)
        b = MO.strobe_beacon(context.scene.cursor.location.copy(), pattern=s.strobe_pattern,
                             period=max(6, int(round(context.scene.render.fps / max(0.05, s.rate)))), f0=f0, f1=f1)
        self.report({'INFO'}, f"{b['light'].name}: {s.strobe_pattern} flash")
        return {'FINISHED'}


class KIN_OT_work_light(bpy.types.Operator):
    bl_idname = 'kinetic.work_light'
    bl_label = 'Selected Lamp = Work Light'
    bl_description = ("Turn the selected lamp objects (an LED work light's LEDs / lens) into a working light: it "
                      "switches on at the start (LED double-start) and floods forward along the Front axis")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = [o for o in context.selected_objects if o.type == 'MESH']
        if not objs:
            self.report({'WARNING'}, 'Select the lamp objects (LEDs, lens)')
            return {'CANCELLED'}
        L = MO.work_light(objs, direction=FWD[s.forward], on=s.start + 13)
        self.report({'INFO'}, f'{L.name} floods along {s.forward}')
        return {'FINISHED'}


class KIN_OT_ball_action(bpy.types.Operator):
    bl_idname = 'kinetic.ball_action'
    bl_label = 'Ball Action'
    bl_description = ('The targets as a grid of small balls, each in the material of the part it stands for (CC Ball '
                      'Action in 3D): drop, twist, spiral, wring, black hole, stretch, wave, exploded view, glitch, '
                      'slice, burst, swell, one of the random motions (popcorn, swarm, scramble, chaos, chunks, '
                      'jitter, rain) over the frame range - long ranges work - or a wind simulation (gust, taffy, '
                      'whirlwind, breeze, shear) that blows the balls off and lets them fall. The originals are hidden')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        f0, f1 = _frames(s)
        if s.ball_mode.startswith('WIND_'):
            o = GF.ball_wind(objs, s.ball_mode[5:], spacing=s.ball_spacing, f0=f0, f1=f1, forward=FWD[s.forward],
                             seed=s.ball_seed, fps=context.scene.render.fps)
            core.set_frames(context.scene, f0, f1)
            self.report({'INFO'}, f'{o.name}: {s.ball_mode[5:].lower()} wind, a simulation: play it through once from '
                                  f'frame {f0} before rendering (or bake it), about 11 s')
            return {'FINISHED'}
        ov = {'Stretch Random': 1.0} if (s.ball_mode == 'STRETCH' and s.ball_random) else None
        o = GF.ball_action(objs, s.ball_mode, spacing=None if s.ball_mode == 'MICRO' else s.ball_spacing, f0=f0, f1=f1,
                           forward=FWD[s.forward], seed=s.ball_seed, overrides=ov, fps=context.scene.render.fps)
        core.set_frames(context.scene, f0, f1)
        self.report({'INFO'}, f'{o.name}: {s.ball_mode.lower()}, {len(o.get("kin_ball_hidden", []))} originals hidden')
        return {'FINISHED'}


class KIN_OT_ball_remove(bpy.types.Operator):
    bl_idname = 'kinetic.ball_remove'
    bl_label = 'Remove Ball Action'
    bl_description = 'Delete the ball objects and show the originals again'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = 0
        for o in [o for o in bpy.data.objects if 'kin_ball_hidden' in o.keys()]:
            GF.remove_ball_action(o)
            n += 1
        self.report({'INFO'}, f'Removed {n} ball objects')
        return {'FINISHED'}


class KIN_OT_fireflies(bpy.types.Operator):
    bl_idname = 'kinetic.fireflies'
    bl_label = 'Add Fireflies'
    bl_description = 'Fireflies spread loosely round and through the targets, each wandering and blinking on its own'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if objs:
            o = GF.fireflies(objs, count=s.fly_count)
        else:
            c = context.scene.cursor.location
            o = GF.fireflies(box=((c.x - 3, c.y - 3, c.z + 0.1), (c.x + 3, c.y + 3, c.z + 2.5)), count=s.fly_count)
        self.report({'INFO'}, f'{o.name}: {s.fly_count} fireflies (bloom makes them glow)')
        return {'FINISHED'}


class KIN_OT_glow_shell(bpy.types.Operator):
    bl_idname = 'kinetic.glow_shell'
    bl_label = 'Add Glow Shell'
    bl_description = 'A soft halo round the targets: glows at the silhouette, clear where it faces you (pairs well with Hologram)'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        o = GF.glow_shell(objs, color=tuple(s.glow_color), strength=s.glow_strength)
        self.report({'INFO'}, f'{o.name} added')
        return {'FINISHED'}


class KIN_OT_smart_layers(bpy.types.Operator):
    bl_idname = 'kinetic.smart_layers'
    bl_label = 'Add Wear Layers'
    bl_description = ("Layer Sanctus smart modules over the painted materials' own shaders (Cycles): worn edges, grime, "
                      "dust or crevice rust. The paint colour and coat stay")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        mats = _materials_of(objs, paint_only=True) or _materials_of(objs)
        if not mats:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        space = bpy.data.objects.get('KFX_Space') or FX.ensure_space(objs, forward=FWD[s.forward])
        n = 0
        for m in mats:
            try:
                n += S.smart_stack(m, s.smart_preset, space)
            except Exception as e:
                self.report({'WARNING'}, f'{m.name}: {e}')
        self.report({'INFO'}, f'{s.smart_preset} layers on {n} shaders (render in Cycles to see them)')
        return {'FINISHED'}


class KIN_OT_key_prop(bpy.types.Operator):
    bl_idname = 'kinetic.key_prop'
    bl_label = 'Animate Property'
    bl_description = "Key a custom property of the active object (rig controls such as tower, main, jib, lift) with the timing preset"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        ob = context.object
        if ob is None or not s.prop_name or s.prop_name not in ob.keys():
            self.report({'WARNING'}, 'Pick an object and one of its custom properties')
            return {'CANCELLED'}
        f0, f1 = _frames(s)
        MO.key_prop(ob, s.prop_name, s.prop_from, s.prop_to, f0, f1, s.preset, s.strength)
        return {'FINISHED'}


class KIN_OT_sanctus_load(bpy.types.Operator):
    bl_idname = 'kinetic.sanctus_load'
    bl_label = 'Load Sanctus Material'
    bl_description = 'Append the Sanctus material (by stem) and put it on the selected objects'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        try:
            m = S.load(s.sanctus_name.strip(), s.sanctus_preset)
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        e = S.entry(s.sanctus_name.strip())
        if e['uv']:
            S.ensure_uvs(context.selected_objects)
        for o in context.selected_objects:
            if hasattr(o, 'active_material'):
                o.active_material = m
        for n in S.engine_notes(s.sanctus_name.strip()):
            self.report({'INFO'}, n)
        return {'FINISHED'}


class KIN_OT_sanctus_animate(bpy.types.Operator):
    bl_idname = 'kinetic.sanctus_animate'
    bl_label = 'Animate Sanctus Input'
    bl_options = {'REGISTER', 'UNDO'}
    mode: EnumProperty(items=[('TIME', 'Drive with time', ''), ('KEY', 'Key from -> to', ''), ('STEP', 'Step (stop-motion)', '')])

    @classmethod
    def description(cls, context, props):
        return {'TIME': 'Drive the input with the frame (seconds x Speed): loops, flicker, flow',
                'KEY': 'Keyframe the input From -> To over the frame range with the timing preset',
                'STEP': 'Jump the input every N frames (seed boil, stop-motion)'}[props.mode]

    def execute(self, context):
        s = _settings(context)
        ob = context.object
        m = ob.active_material if ob else None
        if m is None or s.sanctus_input == 'NONE':
            self.report({'WARNING'}, 'The active material has no Sanctus group')
            return {'CANCELLED'}
        node = S.main_node(m)
        sock = node.inputs[int(s.sanctus_input)]
        f0, f1 = _frames(s)
        if self.mode == 'TIME':
            S.drive_time(m, sock.name, scale=s.time_scale)
        elif self.mode == 'KEY':
            core.key_preset(m.node_tree, core.socket_path(node, sock), 0, s.preset, s.s_from, s.s_to, f0, f1, s.strength, deg=False)
        else:
            S.step_seed(m, sock.name, every=s.step_every, f0=f0, f1=f1)
        return {'FINISHED'}


class KIN_OT_preview(bpy.types.Operator):
    bl_idname = 'kinetic.preview'
    bl_label = 'Render Preview'
    bl_description = 'EEVEE preview of the frame range to //previews/<file>_<frame range>.mp4 (12 samples, AgX)'

    def execute(self, context):
        s = _settings(context)
        sc = context.scene
        w, h = (int(x) for x in s.preview_res.split('x'))
        f0, f1 = sc.frame_start, sc.frame_end
        name = bpy.path.basename(bpy.data.filepath).rsplit('.', 1)[0] or 'untitled'
        PV.render_setup(note=name, res=(w, h), samples=s.preview_samples, frames=(f0, f1), motion_blur=sc.render.use_motion_blur)
        sc.render.filepath = f'//previews/{name}_'
        bpy.ops.render.render('INVOKE_DEFAULT', animation=True)
        return {'FINISHED'}


class KIN_OT_surface_look(bpy.types.Operator):
    bl_idname = 'kinetic.surface_look'
    bl_label = 'Apply Surface Look'
    bl_description = ("Layer a weathering look over the targets' own materials (on copies: Clear brings the originals "
                      "back): sun-faded, dusty, oily, snowy, frosted, scorched or cement. Cycles shows it in full")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        try:
            added = SF.apply(objs, s.surface_look, amount=s.surface_amount, snow_3d=s.surface_snow3d,
                             with_icicles=s.surface_snow3d)
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        extra = f', added {", ".join(o.name for o in added)}' if added else ''
        self.report({'INFO'}, f'{SF.LOOKS[s.surface_look][0]} on {len(objs)} objects{extra}')
        return {'FINISHED'}


class KIN_OT_surface_clear(bpy.types.Operator):
    bl_idname = 'kinetic.surface_clear'
    bl_label = 'Clear Surface Looks'
    bl_description = 'Put the original materials back on the targets and remove the 3D snow, icicles and splats'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        n = SF.clear(_render_objs(context, s))
        self.report({'INFO'}, f'{n} material slots back to the originals')
        return {'FINISHED'}


def _veg_ready(op):
    if not VG.available():
        op.report({'ERROR'}, f'Vegetation library not found: {VG.LIB}')
        return False
    return True


class KIN_OT_veg_around(bpy.types.Operator):
    bl_idname = 'kinetic.veg_around'
    bl_label = 'Grass Round the Subject'
    bl_description = ('Real 3D grass from your vegetation library on the ground round the targets: thick against them, '
                      'thinner underneath, in natural patches, fading out, swaying in a breeze that loops over the frame '
                      'range (instances, so it stays light)')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        if not _veg_ready(self):
            return {'CANCELLED'}
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        kinds = {'WILD': VG.WILD, 'GREEN': VG.GREEN, 'DRY': VG.WILD}[s.veg_kind]
        mat = VG.material('VEG_Grass3D_Dry') if s.veg_kind == 'DRY' else None
        out = VG.around(objs, kinds=kinds, density=s.veg_density, radius=s.veg_radius or None, wind=s.veg_wind,
                        blades=0.0 if s.veg_kind == 'DRY' else s.veg_blades, forward=FWD[s.forward], material=mat,
                        frames=s.duration, fps=context.scene.render.fps)
        if s.veg_kind == 'DRY':
            out += VG.around(objs, kinds=['VEG_CardClump_Dry'], density=s.veg_density * 0.4, radius=s.veg_radius or None,
                             wind=s.veg_wind, forward=FWD[s.forward], seed=9, frames=s.duration,
                             fps=context.scene.render.fps, name='KIN_VegAroundCards')
        self.report({'INFO'}, f'{", ".join(o.name for o in out)}: {VG_ITEMS_LABEL[s.veg_kind]}')
        return {'FINISHED'}


VG_ITEMS_LABEL = {k: n for k, n, _ in VEG_ITEMS}


class KIN_OT_veg_on(bpy.types.Operator):
    bl_idname = 'kinetic.veg_on'
    bl_label = 'Grass on the Subject'
    bl_description = ('Tussocks and blade cards from your vegetation library sprouting from the flat tops of the targets, '
                      'growing with KFX_Control progress: apply the Overgrowth effect first for the moss they grow from')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        if not _veg_ready(self):
            return {'CANCELLED'}
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        space = bpy.data.objects.get('KFX_Space') or FX.ensure_space(objs, forward=FWD[s.forward])
        ctrl = core.ensure_control('KFX_Control', {'progress': 0.0})
        out = VG.on(objs, blades=s.veg_blades * 1.5, space=space, control=ctrl)
        self.report({'INFO'}, f'{", ".join(o.name for o in out)}: grows with KFX_Control["progress"]')
        return {'FINISHED'}


class KIN_OT_machine_splashes(bpy.types.Operator):
    bl_idname = 'kinetic.machine_splashes'
    bl_label = 'Rain Splashes on the Subject'
    bl_description = ('Raindrops bursting on every up-facing surface of the targets (hood, roof, steps, tracks): a crown '
                      'of droplets thrown out and up and an opening ring, looping over the frame range')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        if s.splash_flat:
            o = WE.surface_splashes(objs, density=s.splash_density, size=s.splash_size,
                                    drop_size=s.splash_size * 0.12, loop_frames=s.duration,
                                    fps=context.scene.render.fps, min_up=s.splash_min_up,
                                    min_area=s.splash_min_area, max_faces=8000000)
        else:
            o = WE.surface_splashes(objs, density=s.splash_density, size=s.splash_size,
                                    drop_size=s.splash_size * 0.12, loop_frames=s.duration,
                                    fps=context.scene.render.fps)
        WE.unlight([o])
        self.report({'INFO'}, f'{o.name}: {s.splash_density:g} splashes per m2 per second'
                              + (f' on flat surfaces over {s.splash_min_area:g} m2' if s.splash_flat else ''))
        return {'FINISHED'}


class KIN_OT_rain_unlit(bpy.types.Operator):
    bl_idname = 'kinetic.rain_unlit'
    bl_label = 'Rain Ignores the Lights'
    bl_description = ('Light linking: no light in the file lights the rain and the splashes any more (the selected '
                      'lights only, if any are selected), so a work light, beacon or lightning flash cannot turn '
                      'the drops into harsh white streaks. The rain keeps its own soft glow. Cycles and EEVEE')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        rain = WE.rain_objects()
        if not rain:
            self.report({'WARNING'}, 'No Kinetic rain or splashes in the file')
            return {'CANCELLED'}
        sel = [o for o in context.selected_objects if o.type == 'LIGHT']
        n = WE.unlight(rain, sel or None)
        self.report({'INFO'}, f'{len(rain)} rain objects unlit by {n} lights')
        return {'FINISHED'}


class KIN_OT_ground_mist(bpy.types.Operator):
    bl_idname = 'kinetic.ground_mist'
    bl_label = 'Add Ground Mist'
    bl_description = ('A low, patchy mist round the targets: densest at the ground, thinning out by Height, broken '
                      'into slowly drifting banks that lie in front of and round the subject, not only behind it')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if objs:
            mn, mx = SF.world_bbox(objs)
            ctr = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2)
            ext = max(mx.x - mn.x, mx.y - mn.y)
            ground = mn.z
        else:
            c = context.scene.cursor.location
            ctr, ext, ground = (c.x, c.y), 6.0, c.z
        size = max(12.0, ext * 4.0)
        o = WE.ground_mist(ctr, size=(size, size, s.mist_height * 1.6), density=s.mist_density, height=s.mist_height,
                           ground=ground)
        self.report({'INFO'}, f'{o.name}: {size:.0f} m wide, thins out by {s.mist_height:g} m')
        return {'FINISHED'}


class KIN_OT_paint_apply(bpy.types.Operator):
    bl_idname = 'kinetic.paint_apply'
    bl_label = 'Paint the Machine'
    bl_description = ("Repaint the targets in a brand's colours with the refurbished Sanctus car paint (single-stage "
                      "enamel, orange peel, clear coat; Fleet and Worn add fade, grime, chips to primer and rust): the "
                      "main paint, the second colour and the painted black parts. On copies: Clear brings the "
                      "originals back")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        objs = _render_objs(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        PT.clear(objs)
        if s.paint_brand == 'CUSTOM':
            brand = dict(primary='#%02X%02X%02X' % tuple(int(round(c * 255)) for c in s.paint_custom), dark='#1D1E21')
        else:
            brand = s.paint_brand
        made = PT.apply(objs, brand, s.paint_finish, hide_logos=s.paint_hide_logos)
        if not made:
            self.report({'WARNING'}, 'No painted materials found on the targets')
            return {'CANCELLED'}
        self.report({'INFO'}, f'{len(made)} paint materials ({s.paint_finish}); set Color1 on a paint for an exact match')
        return {'FINISHED'}


class KIN_OT_paint_clear(bpy.types.Operator):
    bl_idname = 'kinetic.paint_clear'
    bl_label = 'Clear Paint Job'
    bl_description = 'Put the original materials back on the targets and show any hidden logos again'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = _settings(context)
        n = PT.clear(_render_objs(context, s))
        self.report({'INFO'}, f'{n} material slots back to the originals')
        return {'FINISHED'}


# ---------------------------------------------------------------------------- panels
class _Panel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Kinetic'


class KIN_PT_main(_Panel, bpy.types.Panel):
    bl_label = 'Kinetic'

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        row = col.row(align=True)
        row.prop(s, 'start')
        row.prop(s, 'duration')
        row = col.row(align=True)
        row.prop(s, 'preset', text='')
        row.prop(s, 'strength', text='')
        col.prop(s, 'whole_collection')
        col.prop(s, 'forward')


class KIN_PT_motion(_Panel, bpy.types.Panel):
    bl_label = 'Object Motion'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        col.prop(s, 'motion', text='')
        row = col.row(align=True)
        row.prop(s, 'amount')
        row.prop(s, 'axis', text='')
        col.operator('kinetic.motion', icon='ANIM')
        col.separator()
        box = col.box()
        box.label(text='Rig / custom property')
        box.prop(s, 'prop_name')
        r = box.row(align=True)
        r.prop(s, 'prop_from')
        r.prop(s, 'prop_to')
        box.operator('kinetic.key_prop', icon='DRIVER')


class KIN_PT_fx(_Panel, bpy.types.Panel):
    bl_label = 'Material FX (Sanctus spin-offs)'
    bl_parent_id = 'KIN_PT_main'

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        col.prop(s, 'effect', text='')
        info = FX.FX.get(s.effect)
        if info and info.get('patterns'):
            col.prop(s, 'fx_pattern', text='Pattern')
        if info:
            col.label(text='from: ' + ', '.join(i.split('/')[-1] for i in info['inspired']), icon='INFO')
        col.prop(s, 'fx_target', text='')
        col.prop(s, 'key_progress')
        r = col.row(align=True)
        r.prop(s, 'p0')
        r.prop(s, 'p1')
        r = col.row(align=True)
        r.operator('kinetic.fx_apply', icon='SHADING_RENDERED')
        r.operator('kinetic.fx_remove', text='', icon='X')
        box = col.box()
        box.label(text='Kept looks (one click)')
        box.prop(s, 'look', text='')
        box.operator('kinetic.look_apply', icon='PRESET')
        ctrl = bpy.data.objects.get('KFX_Control')
        if ctrl is not None:
            for k in ('progress', 'wet'):
                if k in ctrl.keys():
                    col.prop(ctrl, f'["{k}"]', text=k.title(), slider=True)
        col.separator()
        box = col.box()
        box.label(text='3D growth (Overgrowth / Mud Rise)')
        r = box.row(align=True)
        r.prop(s, 'grow_kind', text='')
        r = box.row(align=True)
        r.prop(s, 'grow_density')
        r.prop(s, 'grow_size')
        box.prop(s, 'grow_crevice', slider=True)
        box.operator('kinetic.grow', icon='OUTLINER_OB_POINTCLOUD')


class KIN_PT_fx_settings(_Panel, bpy.types.Panel):
    bl_label = 'Effect Settings'
    bl_parent_id = 'KIN_PT_fx'

    def draw(self, context):
        groups = [g for g in bpy.data.node_groups if g.get('kfx_for') and g.users > 0]
        lay = self.layout
        if not groups:
            lay.label(text='Apply an effect: its colours and sliders show here', icon='INFO')
            return
        for sg in groups:
            box = lay.box()
            box.label(text=str(sg['kfx_for']).replace('KFX_', '').replace('_', ' '), icon='NODETREE')
            col = box.column(align=True)
            for n in FX.settings_nodes(sg):
                if n.bl_idname == 'ShaderNodeCombineXYZ':
                    r = col.row(align=True)
                    r.label(text=n.name)
                    for i in range(3):
                        r.prop(n.inputs[i], 'default_value', text='XYZ'[i])
                else:
                    col.prop(n.outputs[0], 'default_value', text=n.name)


class KIN_PT_lights(_Panel, bpy.types.Panel):
    bl_label = 'Light FX'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        col.prop(s, 'light', text='')
        col.prop(s, 'rate')
        col.operator('kinetic.light', icon='LIGHT')
        col.separator()
        box = col.box()
        box.label(text='Colour palette (selected lights)')
        box.prop(s, 'palette', text='')
        r = box.row(align=True)
        r.prop(s, 'palette_period')
        r.prop(s, 'palette_hold')
        box.operator('kinetic.palette', icon='COLOR')
        col.separator()
        r = col.row(align=True)
        r.operator('kinetic.beacon', icon='LIGHT_SPOT')
        r.prop(s, 'beacon_haze', toggle=True)
        col.prop(s, 'beacon_spill', slider=True)
        r = col.row(align=True)
        r.operator('kinetic.strobe_beacon', icon='LIGHT_POINT')
        r.prop(s, 'strobe_pattern', text='')
        col.operator('kinetic.work_light', icon='LIGHT_AREA')


class KIN_PT_weather(_Panel, bpy.types.Panel):
    bl_label = 'Weather & Sky'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        box = col.box()
        box.label(text='Rain box (loops over the frame range)')
        r = box.row(align=True)
        r.prop(s, 'rain_count')
        r.prop(s, 'rain_splashes')
        r = box.row(align=True)
        r.prop(s, 'rain_wind')
        r.prop(s, 'rain_margin')
        r = box.row(align=True)
        r.prop(s, 'rain_soak', toggle=True)
        r.prop(s, 'rain_storm', toggle=True)
        box.operator('kinetic.rain', icon='MOD_FLUIDSIM')
        r = box.row(align=True)
        r.prop(s, 'splash_density')
        r.prop(s, 'splash_size')
        box.prop(s, 'splash_flat')
        if s.splash_flat:
            r = box.row(align=True)
            r.prop(s, 'splash_min_area')
            r.prop(s, 'splash_min_up')
        box.operator('kinetic.machine_splashes', icon='MOD_OCEAN')
        box.operator('kinetic.rain_unlit', icon='LIGHT')
        box = col.box()
        box.label(text='Ground mist (patchy, drifting)')
        r = box.row(align=True)
        r.prop(s, 'mist_density')
        r.prop(s, 'mist_height')
        box.operator('kinetic.ground_mist', icon='OUTLINER_DATA_VOLUME')
        box = col.box()
        box.label(text='Sky + matching sun (hours)')
        r = box.row(align=True)
        r.prop(s, 'sky_from')
        r.prop(s, 'sky_to')
        r = box.row(align=True)
        r.prop(s, 'sky_sun')
        r.prop(s, 'sky_light')
        box.prop(s, 'sky_bg')
        r = box.row(align=True)
        r.prop(s, 'sky_loop', toggle=True)
        r.prop(s, 'cloud_detail')
        box.operator('kinetic.sky', icon='LIGHT_SUN')
        box = col.box()
        box.label(text='Ground')
        r = box.row(align=True)
        r.prop(s, 'floor_wet')
        r.prop(s, 'floor_puddles')
        box.prop(s, 'floor_ruts')
        box.operator('kinetic.mud_floor', icon='MATERIAL')
        r = box.row(align=True)
        r.prop(s, 'mud_tracks', text='')
        r.prop(s, 'mud_size')
        box.prop(s, 'mud_rain')
        box.operator('kinetic.mud_ground2', icon='MOD_DISPLACE')
        box = col.box()
        box.label(text='Rain on surfaces (Rain Shader water coat)')
        box.prop(s, 'rain_preset', expand=True)
        r = box.row(align=True)
        r.prop(s, 'rain_coat_puddles')
        r.prop(s, 'rain_coat_scale')
        box.operator('kinetic.rain_coat', icon='MATFLUID')


class KIN_PT_sanctus(_Panel, bpy.types.Panel):
    bl_label = 'Sanctus Library'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        lib = S.library_path()
        if lib is None:
            col.label(text='Sanctus Library not found', icon='ERROR')
        r = col.row(align=True)
        r.prop(s, 'sanctus_name', text='')
        r.prop(s, 'sanctus_preset', text='')
        col.operator('kinetic.sanctus_load', icon='MATERIAL')
        col.separator()
        col.label(text='Animate the active material')
        col.prop(s, 'sanctus_input', text='')
        r = col.row(align=True)
        r.prop(s, 's_from')
        r.prop(s, 's_to')
        r = col.row(align=True)
        r.prop(s, 'time_scale')
        r.prop(s, 'step_every')
        r = col.row(align=True)
        r.operator('kinetic.sanctus_animate', text='Time').mode = 'TIME'
        r.operator('kinetic.sanctus_animate', text='Key').mode = 'KEY'
        r.operator('kinetic.sanctus_animate', text='Step').mode = 'STEP'
        col.separator()
        box = col.box()
        box.label(text='Wear layers on the paint (Cycles)')
        box.prop(s, 'smart_preset', text='')
        box.operator('kinetic.smart_layers', icon='BRUSH_DATA')


class KIN_PT_geo(_Panel, bpy.types.Panel):
    bl_label = 'Geometry FX'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        box = col.box()
        box.label(text='Ball Action (the subject as balls)')
        r = box.row(align=True)
        r.prop(s, 'ball_mode', text='')
        r.prop(s, 'ball_spacing')
        r = box.row(align=True)
        r.prop(s, 'ball_seed')
        if s.ball_mode == 'STRETCH':
            r.prop(s, 'ball_random', toggle=True)
        if s.ball_mode.startswith('WIND_'):
            box.label(text='Simulation: play it through once (or bake) before rendering', icon='INFO')
        r = box.row(align=True)
        r.operator('kinetic.ball_action', icon='MESH_UVSPHERE')
        r.operator('kinetic.ball_remove', text='', icon='X')
        box = col.box()
        box.label(text='Fireflies')
        r = box.row(align=True)
        r.prop(s, 'fly_count')
        r.operator('kinetic.fireflies', text='Add', icon='LIGHT_POINT')
        box = col.box()
        box.label(text='Glow shell (soft halo)')
        r = box.row(align=True)
        r.prop(s, 'glow_color', text='')
        r.prop(s, 'glow_strength')
        box.operator('kinetic.glow_shell', icon='SHADING_SOLID')


class KIN_PT_surface(_Panel, bpy.types.Panel):
    bl_label = 'Surface Looks'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        col.prop(s, 'surface_look', text='')
        r = col.row(align=True)
        r.prop(s, 'surface_amount', slider=True)
        if s.surface_look in ('snowy', 'frosted'):
            col.prop(s, 'surface_snow3d')
        r = col.row(align=True)
        r.operator('kinetic.surface_look', icon='MATERIAL')
        r.operator('kinetic.surface_clear', text='', icon='LOOP_BACK')
        col.label(text='Layers on copies of the materials (Cycles)', icon='INFO')


class KIN_PT_paint(_Panel, bpy.types.Panel):
    bl_label = 'Paint Jobs'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        col.prop(s, 'paint_brand', text='')
        if s.paint_brand == 'CUSTOM':
            col.prop(s, 'paint_custom')
        col.prop(s, 'paint_finish', text='')
        col.prop(s, 'paint_hide_logos')
        r = col.row(align=True)
        r.operator('kinetic.paint_apply', icon='BRUSH_DATA')
        r.operator('kinetic.paint_clear', text='', icon='LOOP_BACK')
        col.label(text='Sanctus car paint, refurbished (edges: Cycles)', icon='INFO')


class KIN_PT_veg(_Panel, bpy.types.Panel):
    bl_label = 'Vegetation'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        if not VG.available():
            col.label(text='Vegetation library not found', icon='ERROR')
        col.prop(s, 'veg_kind', text='')
        r = col.row(align=True)
        r.prop(s, 'veg_density')
        r.prop(s, 'veg_blades')
        r = col.row(align=True)
        r.prop(s, 'veg_radius')
        r.prop(s, 'veg_wind')
        col.operator('kinetic.veg_around', icon='OUTLINER_OB_POINTCLOUD')
        col.operator('kinetic.veg_on', icon='OUTLINER_OB_CURVES')


class KIN_PT_preview(_Panel, bpy.types.Panel):
    bl_label = 'Preview'
    bl_parent_id = 'KIN_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        # Mixxer: a song renders with its own settings (Render in Mixxer's Output panel)
        return not core.in_song(context.scene)

    def draw(self, context):
        s = _settings(context)
        col = self.layout.column(align=True)
        r = col.row(align=True)
        r.prop(s, 'preview_res', text='')
        r.prop(s, 'preview_samples')
        col.operator('kinetic.preview', icon='RENDER_ANIMATION')


CLASSES = (KineticSettings, KIN_OT_motion, KIN_OT_beacon, KIN_OT_fx_apply, KIN_OT_fx_remove, KIN_OT_grow, KIN_OT_light,
           KIN_OT_palette, KIN_OT_rain, KIN_OT_sky, KIN_OT_mud_floor, KIN_OT_key_prop, KIN_OT_sanctus_load,
           KIN_OT_sanctus_animate, KIN_OT_preview, KIN_OT_look_apply, KIN_OT_rain_coat, KIN_OT_mud_ground2,
           KIN_OT_strobe_beacon, KIN_OT_work_light, KIN_OT_ball_action, KIN_OT_ball_remove, KIN_OT_fireflies,
           KIN_OT_glow_shell, KIN_OT_smart_layers, KIN_OT_surface_look, KIN_OT_surface_clear, KIN_OT_veg_around,
           KIN_OT_veg_on, KIN_OT_machine_splashes, KIN_OT_rain_unlit, KIN_OT_ground_mist, KIN_OT_paint_apply, KIN_OT_paint_clear,
           KIN_PT_main, KIN_PT_fx, KIN_PT_fx_settings, KIN_PT_paint, KIN_PT_surface, KIN_PT_veg, KIN_PT_lights,
           KIN_PT_weather,
           KIN_PT_geo, KIN_PT_motion, KIN_PT_sanctus, KIN_PT_preview)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.kinetic = PointerProperty(type=KineticSettings)


def unregister():
    del bpy.types.Scene.kinetic
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
