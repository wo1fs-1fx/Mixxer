import sys, os, json
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD, OUT, T = argv[0], argv[1], argv[2], float(argv[3])
sys.path.insert(0, SRC)
import bpy
import mixxer; mixxer.register()
from mixxer import bake
from mixxer.viz import groups, layers, scene as stage
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
info, ctrl, data = bake.bake(sc, AD)
stage.build_stage('BLOOD', info['fps']); groups.ensure_all(force=True)
sc.render.resolution_percentage = 50; sc.eevee.taa_render_samples = 16
os.makedirs(OUT, exist_ok=True)
V = {
 'a_bass_delay': dict(Source='Bass', Mode='Delay', **{'Delay (ms)': 4.0, 'Smoothing (ms)': 4.0, 'Window (ms)': 30.0}),
 'b_mix_xy': dict(Source='Mix (stereo)', Mode='XY', **{'Smoothing (ms)': 3.0, 'Window (ms)': 20.0}),
 'c_vocal_delay': dict(Source='Vocals', Mode='Delay', **{'Delay (ms)': 2.0, 'Smoothing (ms)': 1.5, 'Window (ms)': 25.0}),
 'd_other_delay': dict(Source='Other', Mode='Delay', **{'Delay (ms)': 3.0, 'Smoothing (ms)': 2.5, 'Window (ms)': 25.0}),
 'e_drums_delay': dict(Source='Drums', Mode='Delay', **{'Delay (ms)': 6.0, 'Smoothing (ms)': 5.0, 'Window (ms)': 40.0}),
 'f_gonio_smooth': dict(Source='Mix (stereo)', Mode='Goniometer', **{'Smoothing (ms)': 5.0, 'Window (ms)': 30.0}),
}
f = sc.frame_start + int(T * info['fps'])
for k, v in V.items():
    layers.clear_layers()
    inp = {'Points': 600, 'Scale': 2.6, 'Depth': 0.0, 'Trails': 10, 'Trail Spacing': 0.5, 'Thickness': 0.006, 'Trail Fade': 0.97}
    inp.update(v)
    layers.add_layer('XY', 'Scope', palette='STEEL', glow=4.0, inputs=inp)
    layers._cam(mode=1, radius=8.0, height=1.0, target_z=0.0, lens=42.0)
    sc.frame_set(f)
    sc.render.filepath = os.path.join(OUT, 'xy_%s.png' % k)
    bpy.ops.render.render(write_still=True)
print('XY_DONE', flush=True)
