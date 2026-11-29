"""Import Song / Import Stems on the Unison files (~/Desktop/Mixxer/Unison): 4 stems (Bass, Drums, Piano, Synth) and
the song (mp3).

Blender -b --factory-startup --python bl_unison.py -- <src> <unison_dir> <out_dir> stems|song
Never writes into ~/Music/Mixxer (the cache is <out_dir>/cache).
"""
import json
import os
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, UD, OUT, MODE = argv[0], argv[1], argv[2], argv[3]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXUN', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def wait_jobs(timeout=900):
    from mixxer import jobs
    t = time.time()
    while jobs.JOBS and time.time() - t < timeout:
        jobs._poll()
        time.sleep(0.25)
    return time.time() - t


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, logicui, ops
    from mixxer.engine import roles
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'cache')
    files = sorted(os.path.join(UD, f) for f in os.listdir(UD) if not f.startswith('.'))
    stems = [f for f in files if f.lower().endswith('.wav')]
    song = [f for f in files if f.lower().endswith('.mp3')]
    log('files', [os.path.basename(f) for f in files])
    if MODE == 'stems':
        # what the Import Stems dialog does: the roles guessed from the names, used as they are (no splitting)
        items = roles.assign_roles(stems + song)
        role_map = {i['path']: i['role'] for i in items}
        check('the roles dialog guesses Bass, Drums, Keys (Piano), Synth and the song as the Mix',
              sorted(role_map.values()) == ['BASS', 'DRUMS', 'KEYS', 'MIX', 'SYNTH'],
              {os.path.basename(k): v for k, v in role_map.items()})
        t0 = time.time()
        r = ops.start_import(bpy.context, stems + song, separate=False, role_map=role_map)
        secs = wait_jobs()
    else:
        t0 = time.time()
        r = ops.start_import(bpy.context, song)
        secs = wait_jobs()
    log('import', r, '%.1fs' % (time.time() - t0), '|', sc.mixxer.status, '| error', sc.mixxer.error)
    info = bake.song(sc) or {}
    srcs = sorted(s['role'] for s in info.get('sources', []))
    chans = sorted(bpy.data.objects['AUDIO_CTRL'].get('mx_channels', [])) if 'AUDIO_CTRL' in bpy.data.objects else []
    log('sources', srcs)
    log('channels', chans)
    check('analysed without errors', 'FINISHED' in r and info and not sc.mixxer.error, sc.mixxer.error)
    if MODE == 'stems':
        check('the stems are used as they are: drums, bass, keys, synth + the mix', srcs == ['BASS', 'DRUMS', 'KEYS',
                                                                                            'MIX', 'SYNTH'], srcs)
        need = {'kick', 'snare', 'hats', 'drums', 'bass', 'bass_hit', 'keys', 'keys_hit', 'synth', 'synth_hit', 'mix'}
        check('... each with its channels (kick, snare, hats, bass hits, keys hits, synth hits ...)', need <= set(chans),
              sorted(need - set(chans)))
        strips = sorted(s.name for s in sc.sequence_editor.strips if s.get('mixxer'))
        check('... and its track in the Studio', all(any(n in s_ for s_ in strips) for n in ('Drums', 'Bass', 'Keys',
                                                                                             'Synth')), strips)
        lanes = [ln for ln in logicui.STEM_ORDER if logicui.channels_of(sc, ln)]
        log('mixer lanes with sends', lanes)
        check('... the Mixer has a strip with sends for each', {'drums', 'bass', 'keys', 'synth'} <= set(lanes), lanes)
    else:
        sep = (info.get('separation') or {})
        check('Import Song: split into stems, then analysed', len(srcs) >= 4 and 'DRUMS' in srcs, srcs, sep)
    b = info.get('beats', {})
    log('tempo', b.get('bpm'), b.get('mode'), 'sections', [(s.get('label'), round(s['start'], 1))
                                                          for s in info.get('sections', [])][:12])
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result_%s.json' % MODE), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
