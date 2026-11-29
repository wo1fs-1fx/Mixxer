"""Mixxer settings stored on the scene (scene.mixxer)."""
import os

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from . import paths
from .viz import materials

MODEL_ITEMS = [
    ('htdemucs', 'Fast  (4 stems)', 'Drums, bass, vocals, other. About 15-20 s for a song on the Apple GPU'),
    ('htdemucs_6s', '6 stems (like Logic)', 'Adds guitar and piano: the six stems Logic Pro 11.2 gives'),
    ('htdemucs_ft', 'Best  (4 stems)', 'Fine-tuned bag of 4 models: cleanest, about 4x slower; downloads '
                                       '320 MB the first time'),
    ('bs_roformer_sw', 'BS-RoFormer SW  (6 stems)',
     'Drums, bass, vocals, guitar, piano, other: the strongest public model on the benchmarks. Opt-in: no license is '
     'stated by anyone and it is most likely Apple\'s Logic Pro 11.2 model (personal use at your own risk). '
     'Downloads 699 MB the first time'),
    ('CUSTOM', 'Per stem (Advanced)', 'Each stem from the model you pick under Advanced: the models it needs run '
                                      'once, the set is kept'),
]
SPLIT_MODELS = [('htdemucs', 'Demucs Fast', ''), ('htdemucs_6s', 'Demucs 6 stems', ''),
                ('htdemucs_ft', 'Demucs Best', ''), ('bs_roformer_sw', 'BS-RoFormer SW', '')]
SIX_MODELS = [('NONE', 'None (in Other)', 'No separate stem: its sound stays in Other'),
              ('htdemucs_6s', 'Demucs 6 stems', ''), ('bs_roformer_sw', 'BS-RoFormer SW', '')]
OTHER_PICKS = [('rest', 'The rest of the mix', 'The mix minus every other chosen stem: the set adds up to the song')] + \
    SPLIT_MODELS
COMPARE_C = [('NONE', 'None', 'Compare two models')] + SPLIT_MODELS
FPS_ITEMS = [(str(f), '%d fps' % f, '') for f in (24, 25, 30, 50, 60)]
RES_ITEMS = [('1080p', '1920 x 1080', 'Full HD landscape'), ('4K', '3840 x 2160', 'UHD landscape'),
             ('VERT', '1080 x 1920', 'Vertical (Reels / TikTok / Shorts)'), ('SQUARE', '1080 x 1080', 'Square'),
             ('720p', '1280 x 720', 'Quick preview')]


_LOOK_ITEMS = []


def look_items(self, context):
    # Blender needs Python to keep the strings of dynamic enum items alive: cache the list
    if not _LOOK_ITEMS:
        from .viz.layers import DROPPED, LOOKS
        _LOOK_ITEMS.extend((k, v[0], v[1], v[2], i) for i, (k, v) in enumerate(LOOKS.items()) if k not in DROPPED)
        _LOOK_ITEMS.append(('KEEP', 'Keep my layers', 'Load the new song into the visualizers already in the scene',
                            'LOCKED', len(_LOOK_ITEMS)))
    return _LOOK_ITEMS


def apply_palette(context, pal):
    from .viz import envs, layers, scene as stage
    if pal == 'CUSTOM':
        materials.custom_palette(tuple(context.scene.mixxer.accent_custom))
    context.scene['mx_palette'] = pal
    for o in layers.layer_objects():
        m = layers.viz_mod(o)
        for key in ('Material', 'Logo Material'):    # (Logo / Spline: the solid logo has its own)
            try:
                mat = layers.get_input(m, key) if m else None
            except Exception:
                mat = None
            if mat:
                materials.set_palette(mat, pal)
    stage.set_light_colors(pal)
    envs.recolor(pal)


def _upd_palette(self, context):
    apply_palette(context, self.palette)


def _upd_custom(self, context):
    materials.custom_palette(tuple(self.accent_custom))
    if self.palette != 'CUSTOM':
        self.palette = 'CUSTOM'   # runs _upd_palette
    else:
        apply_palette(context, 'CUSTOM')


def _upd_cam(self, context):
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is not None:
        m = int(self.cam_mode)
        if m == 0:                              # Orbit: the song-following orbit when that preset is on
            from . import orbits
            m = orbits.orbit_mode(context.scene)
        ctrl['mode'] = m
        ctrl.update_tag()
        context.view_layer.update()


class MixxerSettings(bpy.types.PropertyGroup):
    # job state (shown in the panel and the viewport overlay)
    status: StringProperty(default='')
    progress: FloatProperty(default=0.0, min=0.0, max=1.0, subtype='FACTOR')
    busy: BoolProperty(default=False)
    error: StringProperty(default='')
    job_kind: StringProperty(default='')
    # import
    auto_split: BoolProperty(name='Split into stems', default=True,
                             description='Separate a full song into stems (Demucs on the Apple GPU) before analysing. '
                                         'Stems drive cleaner kicks, snares, bass and vocals')
    model: EnumProperty(name='Stem model', items=MODEL_ITEMS, default='htdemucs')
    # Advanced: a model per stem (model 'CUSTOM'); Compare Models
    pick_drums: EnumProperty(name='Drums', items=SPLIT_MODELS, default='bs_roformer_sw')
    pick_bass: EnumProperty(name='Bass', items=SPLIT_MODELS, default='bs_roformer_sw')
    pick_vocals: EnumProperty(name='Vocals', items=SPLIT_MODELS, default='htdemucs_ft')
    pick_guitar: EnumProperty(name='Guitar', items=SIX_MODELS, default='bs_roformer_sw')
    pick_keys: EnumProperty(name='Keys', items=SIX_MODELS, default='bs_roformer_sw')
    pick_other: EnumProperty(name='Other', items=OTHER_PICKS, default='rest')
    compare_a: EnumProperty(name='Model 1', items=SPLIT_MODELS, default='htdemucs_ft')
    compare_b: EnumProperty(name='Model 2', items=SPLIT_MODELS, default='bs_roformer_sw')
    compare_c: EnumProperty(name='Model 3', items=COMPARE_C, default='NONE')
    show_advanced: BoolProperty(name='Advanced', default=False)
    split_drums: BoolProperty(name='Split Drums', default=False,
                              description='Split the drums stem into kick, snare, toms, hi-hat and cymbals with '
                                          'DrumSep (438 MB download the first time): their own tracks in the '
                                          'Studio, and cleaner kick, snare, hats, toms and cymbals channels')
    auto_look: EnumProperty(name='Look on drop', items=look_items,
                            description='Visualizer set built when a song is dropped')
    bpm_hint: FloatProperty(name='Tempo hint', default=0.0, min=0.0, max=250.0,
                            description='0 = automatic. Set it when the detected tempo is double or half')
    fps: EnumProperty(name='Frame rate', items=FPS_ITEMS, default='24')
    cache_dir: StringProperty(name='Song folder', subtype='DIR_PATH', default=paths.DEFAULT_CACHE,
                              description='Where stems and analyses are kept (one folder per song)')
    stems_audible: BoolProperty(name='Hear stems instead of the mix', default=False)
    # look
    palette: EnumProperty(name='Accent', items=[(k, materials.PALETTES[k][5], '') for k in materials.ORDER] +
                          [('CUSTOM', 'Custom', 'The colour picked next to the swatches')],
                          default='BLOOD', update=_upd_palette)
    accent_custom: bpy.props.FloatVectorProperty(name='Custom accent', subtype='COLOR', size=3, min=0.0, max=1.0,
                                                 default=(1.0, 0.012, 0.0), update=_upd_custom,
                                                 description='Pick any accent colour for the visualizers, lights '
                                                             'and environment')
    active_layer: IntProperty(default=0, min=0)
    show_data: BoolProperty(name='Show data inputs', default=False)
    cam_mode: EnumProperty(name='Camera', items=[('0', 'Orbit', 'Beat-synced orbit around the stage'),
                                                 ('1', 'Static', 'Locked front view'),
                                                 ('2', 'Drift', 'Slow sway'),
                                                 ('3', 'Tunnel', 'Inside, looking down the depth axis')],
                           default='0', update=_upd_cam)
    # output
    out_res: EnumProperty(name='Size', items=RES_ITEMS, default='1080p')
    out_dir: StringProperty(name='Output folder', subtype='DIR_PATH',
                            default=os.path.expanduser('~/Movies/Mixxer'))
    out_engine: EnumProperty(name='Engine', items=[('EEVEE', 'EEVEE (fast)', 'Real-time engine, minutes per song'),
                                                   ('CYCLES', 'Cycles (slow, finest)', 'Path tracing')],
                             default='EEVEE')
    out_quality: EnumProperty(name='Quality', items=[('DRAFT', 'Draft', '16 samples, half-res volumes'),
                                                     ('FINAL', 'Final', '64 samples (EEVEE) / 512 (Cycles)')],
                              default='FINAL')
    out_range: EnumProperty(name='Range', items=[('SONG', 'Whole song', ''),
                                                 ('PREVIEW', 'Cycle range', 'The cycle (loop) range when Cycle is on, '
                                                  'like bouncing the cycle area in Logic; else the timeline range'),
                                                 ('LOOP', '8 bars from here', '')], default='SONG')


def register():
    from .ui import MixxerUI
    bpy.utils.register_class(MixxerSettings)
    bpy.utils.register_class(MixxerUI)
    bpy.types.Scene.mixxer = bpy.props.PointerProperty(type=MixxerSettings)
    bpy.types.WindowManager.mixxer_ui = bpy.props.PointerProperty(type=MixxerUI)


def unregister():
    from .ui import MixxerUI
    del bpy.types.WindowManager.mixxer_ui
    del bpy.types.Scene.mixxer
    bpy.utils.unregister_class(MixxerUI)
    bpy.utils.unregister_class(MixxerSettings)
