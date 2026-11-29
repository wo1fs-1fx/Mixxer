"""mixxer_kit, every call, in a background Mixxer: no window, no MCP.

    "<...>/Mixxer.app/Contents/MacOS/Mixxer" -b --python agent/tests/kit_test.py -- <song folder> <out dir> [--src DIR]

<song folder>: an analysed song (a folder with analysis.json; it is copied into <out dir> first and the copy is
opened). --src: Mixxer's source to load instead of the app's own copy (<M>/src while developing). HOME should be a
scratch folder (env HOME=<dir>): the test saves a Look and a project, and they go under it.
Prints MXKIT lines, the last 'MXKIT DONE passed/all'; writes <out dir>/kit_test.json. Exit 0 when all pass."""
import json
import os
import shutil
import sys
import traceback

import bpy

argv = sys.argv[sys.argv.index('--') + 1:]
SONG0, OUT = argv[0], os.path.abspath(argv[1])
SRC = argv[argv.index('--src') + 1] if '--src' in argv else os.path.join(
    bpy.utils.resource_path('LOCAL'), 'scripts', 'startup', 'bl_app_templates_system', 'Mixxer', 'src')
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT, exist_ok=True)
RES = {'checks': [], 'src': SRC}


def log(*a):
    print('MXKIT', *a, flush=True)


def check(name, ok, info=''):
    RES['checks'].append([name, bool(ok), str(info)[:300]])
    log('ok  ' if ok else 'FAIL', name, '' if ok else info)
    return ok


def run(name, fn):
    try:
        return fn()
    except Exception:
        check(name, False, traceback.format_exc()[-400:])
        return None


try:
    sys.path.insert(0, SRC)
    sys.path.insert(0, os.path.dirname(HERE))
    import mixxer
    mixxer.register()
    import mixxer_kit as mk
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    song = os.path.join(OUT, 'song')
    if os.path.exists(song):
        shutil.rmtree(song)
    shutil.copytree(SONG0, song, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'analyses', '_camstrip'))
    # ---- before a song
    st = mk.status()
    check('status() with no song: the app, no song, not busy', st['song'] is None and not st['busy'] and
          st['app']['blender'].startswith('5.') and ('Mixxer' in st['app']['settings'] or
                                                    not os.environ.get('BLENDER_USER_CONFIG')), st['app'])
    check('help() lists the calls', len(mk.help()) > 35 and 'put_on' in mk.help(), len(mk.help()))
    r = mk.put_on('Lattice Isolines')
    check('put_on() before a song says there is none', r['put_on'] is False and 'no song' in r['why'], r)
    # ---- a song from its folder
    src = mk.song_sources(song)
    check('song_sources() lists the mix and whether it is there', src['sources'] and src['sources'][0]['role'] == 'MIX',
          src)
    r = mk.open_song_folder(song)
    st = mk.status()
    check('open_song_folder(): the song is open, its frames the scene\'s, a Look on',
          r['opened'] and st['song'] and st['song']['frames'] > 100 and st['frame']['end'] > 100 and
          len(st['visualizers']) >= 1, (r, st['song']))
    mo = mk.moments()
    check('moments(): sections with frames inside the song', mo['sections'] and all(
        mo['first_frame'] <= s['from'] <= mo['last_frame'] for s in mo['sections']), mo['sections'][:2])
    g = mk.goto(seconds=10.0)
    check('goto(seconds): the frame for it',
          g['frame'] == st['frame']['start'] + int(round(10.0 * st['song']['fps'])), g)
    b5 = mk.goto(bar=5)
    check('goto(bar=5) and goto(section=0): the bar line\'s frame, the section\'s first', b5['frame'] > 1 and
          mk.moments()['bar_now'] == 5 and mo['bars'] > 8 and
          mk.goto(section=0)['frame'] == mo['sections'][0]['from'], (b5, mo['bars']))
    # ---- presets
    ps = mk.presets('lattice')
    check('presets(search): found by word, all 498 counted', ps['of'] == 498 and 5 <= ps['found'] <= 30 and
          any(p['label'] == 'Lattice Isolines' for p in ps['presets']), (ps['of'], ps['found']))
    check('presets(artist=...) and the artists', len(mk.presets(artist='Ducky 3D', limit=500)['presets']) > 20 and
          'Modular' in ps['artists'], ps['artists'])
    pr = mk.preset('Lattice Isolines')
    check('preset(label): its recipe as data', pr['key'] == 'DK_LATTICEISO' and 'look' in pr['recipe'], pr['key'])
    r = mk.put_on('Lattice Isolines')
    st = mk.status()
    check('put_on(label): the preset is on, its two visualizers there', r['put_on'] and
          st['preset']['key'] == 'DK_LATTICEISO' and len(st['visualizers']) == 2, (r, st['preset']))
    try:
        mk.put_on('no such preset anywhere')
        check('put_on() of a name that fits none raises', False)
    except KeyError as e:
        check('put_on() of a name that fits none raises', 'no preset' in str(e), e)
    # ---- Preset Settings
    cs = mk.controls()
    kinds = {}
    for c in cs['controls']:
        kinds.setdefault(c['kind'], []).append(c)
    check('controls(): colours, numbers and sections, each with a ref of its own', cs['count'] > 20 and
          kinds.get('colour') and kinds.get('number') and len(set(c['ref'] for c in cs['controls'])) == cs['count'] and
          any('Colour' in s for s in cs['sections']) and any('Shape & Motion' in s for s in cs['sections']),
          (cs['count'], cs['sections'][:6]))
    col = kinds['colour'][0]
    m0 = mk.masters()
    m1 = mk.masters(hue=40.0, saturation=1.3, glow=1.5)
    c2 = [c for c in mk.controls()['controls'] if c['ref'] == col['ref']]
    check('masters(): Hue (degrees), Saturation and Glow set and read, the colours turned with them',
          m0['hue'] == 0.0 and abs(m1['hue'] - 40.0) < 1e-4 and abs(m1['saturation'] - 1.3) < 1e-4 and
          abs(m1['glow'] - 1.5) < 1e-4 and c2 and c2[0]['value'] != col['value'], (m0, m1, c2[:1]))
    mk.reset_colours()
    m2 = mk.masters()
    c2 = [c for c in mk.controls()['controls'] if c['ref'] == col['ref']]
    check('reset_colours(): the masters at 0 / 1 / 1 and the colours they turned as the preset made them',
          m2['hue'] == 0.0 and abs(m2['glow'] - 1.0) < 1e-4 and c2 and c2[0]['value'] == col['value'],
          (m2, c2[:1], col['value']))
    r = mk.set_control(col['ref'], '#00ff40')
    again = [c for c in mk.controls()['controls'] if c['ref'] == col['ref']]
    check('set_control(colour ref, "#rrggbb"): the colour is that now', r['now'] == '#00ff40' and again and
          again[0]['value'] == '#00ff40', (col, r))
    num = next(c for c in kinds['number'] if c.get('range') and not c.get('greyed') and isinstance(c['value'], float)
               and c['range'][1] - c['range'][0] > 0.5 and not c['section'].startswith('Colour'))
    want = round(num['range'][0] + 0.37 * (num['range'][1] - num['range'][0]), 4)
    r = mk.set_control(num['ref'], want)
    check('set_control(number ref, value): set and read back', abs(float(r['now']) - want) < 1e-3, (num, r))
    sw = kinds.get('switch') or []
    if sw:
        r = mk.set_control(sw[0]['ref'], not sw[0]['value'])
        check('set_control(switch ref): flipped', r['now'] == (not sw[0]['value']), (sw[0], r))
        mk.set_control(sw[0]['ref'], sw[0]['value'])
    sm = mk.controls(section='Shape & Motion')
    check('controls(section): only that section', sm['count'] > 5 and all(
        'Shape & Motion' in c['section'] for c in sm['controls']), sm['count'])
    try:
        mk.set_control('Colour / no such control', 1)
        check('set_control() of a ref that is not there raises', False)
    except KeyError:
        check('set_control() of a ref that is not there raises', True)
    # ---- one visualizer
    vz = mk.visualizers()
    ins = mk.inputs(0)
    floats = [i for i in ins['inputs'] if i['type'] == 'Float' and isinstance(i['value'], float)]
    check('visualizers() and inputs(0): its inputs by panel, with values', len(vz) == 2 and vz[0]['nodes'] and
          len(ins['inputs']) > 10 and len(floats) > 5, (vz[0], len(ins['inputs'])))
    f0 = floats[0]
    r = mk.set_input(vz[0]['name'], f0['name'], float(f0['value']) + 0.25)
    check('set_input(): set and read back', abs(float(r['now']) - (float(f0['value']) + 0.25)) < 1e-4, r)
    mk.set_input(0, f0['name'], f0['value'])
    mat = mk.material(0)
    check('material(0): the surface\'s knobs', 'MX Glow' in mat['knobs'], mat)
    g0 = mat['knobs']['MX Glow']
    r = mk.set_material(0, 'MX Glow', float(g0) + 1.0)
    check('set_material(): the glow up by one', abs(float(r) - (float(g0) + 1.0)) < 1e-4, (g0, r))
    mk.set_material(0, 'MX Glow', g0)
    # ---- the music in it
    ch = mk.channels()
    check('channels(): kick, snare, bass among them', all(c in ch for c in ('kick', 'snare', 'bass')), ch)
    tg = mk.reactions(0)[0]['targets']
    r = mk.react(0, 'mat:MX Glow', 'kick', 2.0)
    rs = mk.reactions(0)[0]['reactions']
    check('react(): the glow follows the kick (one link, a driver on the knob)', 'mat:MX Glow' in tg and
          any(x['target'] == 'mat:MX Glow' and x['channel'] == 'kick' and abs(x['amount'] - 2.0) < 1e-6 for x in rs),
          rs)
    r2 = mk.set_reaction(0, r['id'], amount=3.5, channel='snare')
    check('set_reaction(): another amount and channel', abs(r2['amount'] - 3.5) < 1e-6 and r2['channel'] == 'snare', r2)
    left = mk.unreact(0, r['id'])
    check('unreact(): the link is gone, the glow back at its base', not any(x['id'] == r['id'] for x in left) and
          abs(float(mk.material(0)['knobs']['MX Glow']) - float(g0)) < 1e-4, (left, mk.material(0)['knobs']['MX Glow']))
    # ---- camera and picture
    cam = mk.camera()
    if cam and cam['knobs']:
        r = mk.set_camera(lens=24.0, height=2.5)
        check('camera() / set_camera(): the lens and the height', abs(r['lens'] - 24.0) < 1e-4 and
              abs(mk.camera()['knobs']['height']['value'] - 2.5) < 1e-4, r)
        try:
            mk.set_camera(zoom=3)
            check('set_camera() of a knob that is not one raises', False)
        except KeyError:
            check('set_camera() of a knob that is not one raises', True)
    else:
        check('camera(): the house camera', False, cam)
    gr = mk.grade()
    if 'bloom' in gr:
        r = mk.set_grade(bloom=float(gr['bloom']) + 0.2)
        check('grade() / set_grade(): the bloom up', abs(r['bloom'] - (float(gr['bloom']) + 0.2)) < 1e-4, (gr, r))
    else:
        check('grade(): what the scene\'s grade has', 'exposure' in gr, gr)
    # ---- looking
    rs0 = mk.render_settings()
    mk.goto(frame=mo['first_drop'] or 240)
    sh = run('shot()', lambda: mk.shot(os.path.join(OUT, 'shot.png'), percent=25))
    if sh is not None:
        big = os.path.getsize(sh['picture']) if sh['picture'] else 0
        check('shot(): a picture of the frame, and every output setting back as it was', sh['picture'] and
              big > 5000 and sh['output_settings_back'] and mk.render_settings() == rs0, (sh, big))
    r = mk.render_settings(width=1280, height=720, start=100, end=200, folder=os.path.join(OUT, 'renders'))
    check('render_settings(): size, frames and folder set', r['size'] == [1280, 720] and r['frames'] == [100, 200] and
          r['output'].startswith(os.path.join(OUT, 'renders')), r)
    mk.render_settings(width=rs0['size'][0], height=rs0['size'][1], start=rs0['frames'][0], end=rs0['frames'][1])
    # ---- Looks, sets, accents
    lk = mk.looks()
    check('looks(): the Looks with their labels', len(lk) > 100 and any(c['key'] == 'RIBBONS' for c in lk), len(lk))
    r = mk.put_look('RIBBONS')
    check('put_look(): the Look\'s visualizers', r['put_on'] and len(r['visualizers']) >= 1 and
          mk.status()['look'] == 'RIBBONS', r)
    ev = mk.environments()
    check('environments(): the sets', len(ev) > 10 and any(c['key'] == 'VOID' for c in ev), len(ev))
    other = next(c['key'] for c in ev if c['key'] not in ('VOID', 'TRANSPARENT'))
    r = mk.put_environment(other)
    check('put_environment(): the set is on', r['put_on'] and mk.status()['environment'] == other, r)
    ac = mk.accents()
    k2 = next(a['key'] for a in ac['accents'] if a['key'] != ac['now'])
    r = mk.set_accent(k2)
    check('accents() / set_accent(): another accent', r['set'] and r['accent'] == k2, (ac['now'], r))
    # ---- My Looks and the project
    home = os.path.expanduser('~')
    if 'Desktop/Mixxer/_work' in home or '/mx_' in home or 'home' in os.path.basename(home):
        r = mk.save_look('Kit Test Look')
        check('save_look(): saved as one of My Looks', r['saved'] and any('Kit' in n for n in r['my_looks']), r)
        r = mk.save_look('Kit Test Look')
        check('save_look() of a name that is taken refuses', r['saved'] is False, r)
        mk.put_on('Rolling HUD')
        r = mk.put_my_look(mk.my_looks()[0])
        check('put_my_look(): the saved Look back on the song', r['put_on'] and len(r['visualizers']) >= 1, r)
        pj = os.path.join(OUT, 'kit_project.blend')
        if os.path.exists(pj):
            os.replace(pj, pj + '.old')
        r = mk.save_project(pj)
        check('save_project(path): the .blend is there', r['saved'] and os.path.isfile(pj), r)
        r = mk.save_project(pj[:-6] + '_2')
        r2 = mk.save_project(pj)
        check('save_project() does not replace another file', r['saved'] and r2['saved'] is False, (r, r2))
        f0 = bpy.context.scene.frame_start
        lr = mk.long_render(out=os.path.join(OUT, 'long'), start=f0, end=f0 + 5, percent=25, chunk=3, dry_run=True)
        check('long_render(dry_run=True): the saved project read by a background Mixxer, what it would render '
              '(with no app around it, as in a plain bpy module, it says what it needs)',
              (lr.get('dry_run') and lr['exit'] == 0 and any('dry run' in x for x in lr['said']) and
               any('2 chunks of 3' in x for x in lr['said'])) or 'Mixxer.app' in lr.get('why', ''), lr)
        ls = mk.long_render_status(out=os.path.join(OUT, 'long'))
        check('long_render_status(): nothing running, no frames', ls['running'] is False and
              ls['frames_there'] == 0 and ls['video'] is None, ls)
        check('stop_long_render() with nothing running says so', mk.stop_long_render(
            out=os.path.join(OUT, 'long'))['stopped'] is False)
    else:
        check('HOME is a scratch folder (My Looks and the project are saved under it)', False, home)
    # ---- an FX Playlist design: its own controls
    r = mk.put_on('FXP_ORB')
    cs = mk.controls()
    check('an FX Playlist preset: on, and its settings listed', r['put_on'] and mk.status()['fx_playlist'] and
          cs['count'] >= 1, (r, cs['count'], cs['sections']))
    # ---- a song folder from another Mac
    moved = os.path.join(OUT, 'moved', os.path.basename(song) + ' abc12345')
    if os.path.exists(os.path.dirname(moved)):
        shutil.rmtree(os.path.dirname(moved))
    shutil.copytree(song, moved)
    a = json.load(open(os.path.join(moved, 'analysis.json')))
    mixdir = os.path.join(OUT, 'mixes')
    os.makedirs(os.path.join(moved, 'stems'), exist_ok=True)
    os.makedirs(mixdir, exist_ok=True)
    import wave

    def tone(path):                                    # (a second of quiet: an audio file to find)
        with wave.open(path, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b'\x00\x00' * 8000)
    tone(os.path.join(mixdir, 'kit_mix.wav'))
    tone(os.path.join(moved, 'stems', 'kit_drums.wav'))
    there = '/Users/someone_else/Music/Mixxer/' + os.path.basename(moved)
    mix = next(s for s in a['sources'] if s.get('role') == 'MIX')
    mix['path'] = '/Users/someone_else/Downloads/kit_mix.wav'
    a['sources'] = [mix, dict(mix, role='DRUMS', label='Drums', key='drums', path=there + '/stems/kit_drums.wav'),
                    dict(mix, role='BASS', label='Bass', key='bass', path=there + '/stems/not_there.wav')]
    json.dump(a, open(os.path.join(moved, 'analysis.json'), 'w'))
    dry = mk.relink_song(moved, search=[mixdir])
    wet = mk.relink_song(moved, search=[mixdir], write=True)
    after = mk.song_sources(moved)
    check('relink_song(): the mix found by its name, a stem inside the folder, one that is nowhere reported; it '
          'says what it would do, then writes it, the old file kept beside it',
          len(dry['changed']) == 2 and len(dry['still_missing']) == 1 and not dry['written'] and wet['written'] and
          os.path.isfile(os.path.join(moved, 'analysis.json.before_relink')) and
          [s['there'] for s in after['sources']] == [True, True, False], (dry, wet))
    r = mk.open_song_folder(moved)
    check('open_song_folder() of the relinked folder: open, the one file that is nowhere named as missing',
          r['opened'] and len(r['audio_missing']) == 1 and r['audio_missing'][0]['role'] == 'BASS', r)
    sg = mk.songs(os.path.join(OUT, 'moved'))
    check('songs(root): the analysed songs of a folder', len(sg) == 1 and sg[0]['name'], sg)
except Exception:
    traceback.print_exc()
    check('the test ran through', False, traceback.format_exc()[-600:])
n = sum(1 for c in RES['checks'] if c[1])
json.dump(RES, open(os.path.join(OUT, 'kit_test.json'), 'w'), indent=1)
log('DONE %d/%d' % (n, len(RES['checks'])))
sys.exit(0 if n == len(RES['checks']) else 1)
