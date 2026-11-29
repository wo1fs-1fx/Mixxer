"""Make a StemSync-style test scene (no Mixxer involved), the way the StemSync skill builds one:

  AUDIO_CTRL   an empty with one custom property per channel keyed on every frame + <name>_gain
  links        drivers 'b + a*ch*g' with Base / Amount stored as ss_<key>_b / ss_<key>_a on the driven data-block
  audio        the stems and the mix as sound strips (and the paths in scene['stemsync'], like the add-on keeps them)

The channels are Mixxer's analysis of the test song, reshaped (so the test can tell StemSync's curves from
Mixxer's own) and resampled to 30 fps (so the scene's frame rate is not Mixxer's default), plus StemSync-only
channels ('synth', 'synth_hit'). Saves <out_dir>/SS_Wraith.blend and <out_dir>/ss_truth.npz (the channels).

Blender -b --factory-startup --python bl_ss_make.py -- <analysis_dir> <out_dir>
"""
import json
import os
import shutil
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
AD, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)
FPS = 30

info = json.load(open(os.path.join(AD, 'analysis.json')))
z = np.load(os.path.join(AD, 'arrays.npz'))
fps0 = int(info['fps'])
n0 = int(info['n_frames'])
dur = n0 / fps0
n = int(np.ceil(dur * FPS))


def rs(v):
    """24 fps -> 30 fps (linear)."""
    v = np.asarray(v, np.float32)[:n0]
    return np.interp(np.arange(n) / FPS, np.arange(len(v)) / fps0, v).astype(np.float32)


def decay(v, rel):
    """Re-shape a hit curve: a longer release (StemSync's own release setting)."""
    out = np.zeros_like(v)
    k = np.exp(-1.0 / max(rel * FPS, 1e-3))
    acc = 0.0
    for i, x in enumerate(v):
        acc = max(float(x), acc * k)
        out[i] = acc
    return out


ch = {}
ch['kick'] = np.clip(rs(z['ch_kick']) ** 0.7, 0, 1)
ch['snare'] = decay(rs(z['ch_snare']), 0.3)
ch['hats'] = rs(z['ch_hats']) * 0.8
ch['drums'] = rs(z['ch_drums'])
ch['bass'] = rs(z['ch_bass'])
ch['bass_hit'] = rs(z['ch_bass_hit'])
ch['vocals'] = rs(z['ch_vocals'])
ch['vocals_gate'] = rs(z['ch_vocals_gate'])
ch['synth'] = rs(z['ch_other']) * 0.9                 # StemSync-only names
ch['synth_hit'] = decay(rs(z['ch_other_hit']), 0.15)
ch['mix'] = rs(z['ch_mix'])
ch['beat'] = rs(z['ch_beat'])
ch['beat_pulse'] = rs(z['ch_beat_pulse'])
ch['bar_pulse'] = rs(z['ch_bar_pulse'])
ch['kick_acc'] = np.cumsum((ch['kick'][1:] > 0.6) & (ch['kick'][:-1] <= 0.6)).astype(np.float32)
ch['kick_acc'] = np.concatenate([[0.0], ch['kick_acc']]).astype(np.float32)

# ---------------------------------------------------------------- the scene
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc.render.fps, sc.render.fps_base = FPS, 1.0
sc.frame_start, sc.frame_end = 1, n
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.engine = 'BLENDER_EEVEE'
sc.render.filepath = '//render_run_one/'

ctrl = bpy.data.objects.new('AUDIO_CTRL', None)
sc.collection.objects.link(ctrl)
ad = ctrl.animation_data_create()
act = bpy.data.actions.new('AUDIO_CTRL_StemSync')
ad.action = act
slot = act.slots.new(id_type='OBJECT', name='AUDIO_CTRL')
ad.action_slot = slot
from bpy_extras.anim_utils import action_ensure_channelbag_for_slot  # noqa: E402
fcs = action_ensure_channelbag_for_slot(act, slot).fcurves
frames = np.arange(n, dtype=np.float32) + 1
for nm, v in ch.items():
    ctrl[nm] = float(v[0])
    ctrl[nm + '_gain'] = 1.0
    fc = fcs.new('["%s"]' % nm)
    fc.keyframe_points.add(n)
    co = np.empty(2 * n, np.float32)
    co[0::2], co[1::2] = frames, v
    fc.keyframe_points.foreach_set('co', co)
    fc.keyframe_points.foreach_set('interpolation', np.ones(n, np.int32))
    fc.update()
ctrl['kick_gain'] = 1.3                                  # a gain the user set
ctrl['ss_version'] = '1.4'


def link(idb, path, channel, key, base, amount, index=-1, holder=None):
    """holder: the data-block that keeps Base / Amount (a material for its embedded node tree's sockets: driver
    variables can't point at an embedded node tree)."""
    holder = holder or idb
    holder['ss_%s_b' % key] = base
    holder['ss_%s_a' % key] = amount
    fc = idb.driver_add(path, index) if index >= 0 else idb.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    for vn, tid, dp in (('ch', ctrl, '["%s"]' % channel), ('g', ctrl, '["%s_gain"]' % channel),
                        ('b', holder, '["ss_%s_b"]' % key), ('a', holder, '["ss_%s_a"]' % key)):
        var = d.variables.new()
        var.name = vn
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'OBJECT' if isinstance(tid, bpy.types.Object) else \
            'MATERIAL' if isinstance(tid, bpy.types.Material) else \
            'NODETREE' if isinstance(tid, bpy.types.NodeTree) else 'LIGHT'
        var.targets[0].id = tid
        var.targets[0].data_path = dp
    d.expression = 'b + a*ch*g'
    return fc


# a cube whose emission follows the kick, and that stretches with the bass; a light on the snare
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 1))
cube = bpy.context.active_object
cube.name = 'SS_Cube'
mat = bpy.data.materials.new('SS_Emit')
nt = mat.node_tree if mat.node_tree else None
if nt is None:
    mat.use_nodes = True
    nt = mat.node_tree
nt.nodes.clear()
em = nt.nodes.new('ShaderNodeEmission')
em.name = 'Emission'
out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(em.outputs[0], out.inputs[0])
em.inputs[0].default_value = (1.0, 0.2, 0.05, 1.0)
cube.data.materials.append(mat)
link(nt, 'nodes["Emission"].inputs[1].default_value', 'kick', 'emit', 0.5, 20.0,    # on the material's node tree
     holder=mat)
link(cube, 'scale', 'bass', 'scale', 1.0, 0.6, index=2)
ld = bpy.data.lights.new('SS_Light', 'POINT')
lo = bpy.data.objects.new('SS_Light', ld)
lo.location = (2, -2, 3)
sc.collection.objects.link(lo)
link(ld, 'energy', 'snare', 'power', 100.0, 900.0)
cd = bpy.data.cameras.new('SS_Cam')
cam = bpy.data.objects.new('SS_Cam', cd)
cam.location = (0.0, -9.0, 2.5)
cam.rotation_euler = (np.radians(80), 0.0, 0.0)
sc.collection.objects.link(cam)
sc.camera = cam
cd.lens = 35.0

# ---------------------------------------------------------------- audio: copies of the stems, strips + the add-on's paths
srcs = []
stems = os.path.join(OUT, 'Stems')
os.makedirs(stems, exist_ok=True)
for s in info['sources']:
    p = s['path']
    role = s['role'].title()
    dst = os.path.join(stems, 'Wraith_%s.wav' % role if s['role'] != 'MIX' else 'Wraith.wav')
    if not os.path.exists(dst):
        shutil.copy2(p, dst)
    srcs.append((role, dst))
seq = sc.sequence_editor_create()
for i, (role, p) in enumerate(srcs):
    st = seq.strips.new_sound(role, p, i + 1, 1)
    st.mute = role != 'Mix'
sc['stemsync'] = {'sources': [{'path': p, 'role': r.upper()} for r, p in srcs], 'version': '1.4'}

np.savez(os.path.join(OUT, 'ss_truth.npz'), **{k: v for k, v in ch.items()})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'SS_Wraith.blend'))
print('SSMAKE done', n, 'frames at', FPS, 'fps', sorted(ch), [os.path.basename(p) for _, p in srcs])
