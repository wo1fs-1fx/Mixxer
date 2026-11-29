"""Do sound strips inside a meta strip play, follow meta.volume / meta.mute, and does the meta grow when a child
moves? Blender -b --factory-startup --python meta_probe.py -- <wav> <out_dir>"""
import os
import sys
import traceback

import bpy

argv = sys.argv[sys.argv.index('--') + 1:]
WAV, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)


def log(*a):
    print('MXMETA', *a, flush=True)


def rms(path):
    import numpy as np
    import wave
    with wave.open(path) as w:
        n = w.getnframes()
        b = w.readframes(n)
        sw = w.getsampwidth()
    a = np.frombuffer(b, dtype=np.int16 if sw == 2 else np.int32).astype(np.float64)
    a /= 32768.0 if sw == 2 else 2147483648.0
    return float(np.sqrt((a * a).mean())) if len(a) else 0.0


try:
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 240
    seq = sc.sequence_editor_create()
    s1 = seq.strips.new_sound('r1', WAV, 2, 1)
    s2 = seq.strips.new_sound('r2', WAV, 3, 121)
    log('strips', [(s.name, s.channel, s.frame_final_start, s.frame_final_end) for s in seq.strips])
    # make a meta from both
    for s in seq.strips:
        s.select = s.name in ('r1', 'r2')
    with bpy.context.temp_override(scene=sc):
        try:
            r = bpy.ops.sequencer.meta_make()
            log('meta_make', r)
        except Exception as e:
            log('meta_make failed', e)
    metas = [s for s in seq.strips if s.type == 'META']
    log('top level', [(s.name, s.type, s.channel, s.frame_final_start, s.frame_final_end) for s in seq.strips])
    if not metas:
        # API way: new_meta + move_to_meta
        m = seq.strips.new_meta('Track', 5, 1)
        log('new_meta', m, m.frame_final_start, m.frame_final_end)
        for s in [s for s in seq.strips if s.type == 'SOUND']:
            s.move_to_meta(m)
        log('after move', [(s.name, s.type, s.frame_final_start, s.frame_final_end) for s in seq.strips],
            [(s.name, s.frame_final_start) for s in m.strips])
        metas = [m]
    m = metas[0]
    log('meta', m.name, 'volume' in dir(m), m.volume, m.frame_final_start, m.frame_final_end,
        [(s.name, s.frame_final_start, s.frame_final_end) for s in m.strips])
    # move a child later: does the meta grow?
    c = m.strips[-1]
    c.frame_start = c.frame_start + 60
    log('after child move', m.frame_final_start, m.frame_final_end, [(s.name, s.frame_final_start, s.frame_final_end)
                                                                     for s in m.strips])
    # mixdown at volume 1, 0.25, muted
    for tag, vol, mute in (('v1', 1.0, False), ('v025', 0.25, False), ('mute', 1.0, True)):
        m.volume, m.mute = vol, mute
        p = os.path.join(OUT, 'mix_%s.wav' % tag)
        with bpy.context.temp_override(scene=sc):
            bpy.ops.sound.mixdown(filepath=p, container='WAV', codec='PCM', format='S16', mixrate=44100,
                                  check_existing=False)
        log('mixdown', tag, round(rms(p), 5))
    log('strips_all', [(s.name, s.type, getattr(s, 'parent_meta', lambda: None)() and s.parent_meta().name)
                       for s in seq.strips_all])
    log('DONE')
except Exception:
    log('ERROR', traceback.format_exc())
