#!/usr/bin/env python3
"""setup_this_mac.py on a made-up song library, with nothing but Python 3 (no Mixxer, no Blender):

    python3 agent/tests/setup_test.py [scratch dir]

Builds a pretend 'Mac the songs came from' (a home with ~/Music/Mixxer, a song made from a file in ~/Downloads, one
made from stems in the Mixxer folder, one whose audio changed since, a My Look), packs it the way the package is
packed (--make-manifest), then installs it into a pretend home on 'this Mac' - once in a home somewhere else and
once in a home INSIDE the old one (old paths are then the start of new ones: nothing may be translated twice).
Prints SETUPTEST lines, the last 'SETUPTEST DONE passed/all'. Exit 0 when all pass."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), 'setup_this_mac.py')
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='mx_setup_test_')
if os.path.isdir(ROOT) and os.listdir(ROOT):            # (a scratch folder used before: a new one inside it)
    ROOT = tempfile.mkdtemp(prefix='run_', dir=ROOT)
CHECKS = []


def check(name, ok, info=''):
    CHECKS.append(bool(ok))
    print('SETUPTEST', 'ok  ' if ok else 'FAIL', name, '' if ok else str(info)[:500], flush=True)
    return ok


def write(p, data, mtime=None):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb' if isinstance(data, bytes) else 'w') as f:
        f.write(data)
    if mtime:
        os.utime(p, (mtime, mtime))


def sha(entries):
    h = hashlib.sha1()
    for p, size, mt in sorted(entries):
        h.update(('%s|%d|%d' % (p, size, mt)).encode())
    return h.hexdigest()


def make_song(lib, label, inputs, version='v7', stale=False, kept=True):
    """A song folder as Mixxer leaves it. inputs: [(path, role)]"""
    ent = [(p, os.path.getsize(p), int(os.path.getmtime(p)) + (5 if stale else 0)) for p, _r in inputs]
    h = sha(ent)
    d = os.path.join(lib, '%s %s' % (label, h[:8]))
    key = '%s|True|htdemucs|24|None|None|None|None|4|-|-|bt|%s' % (h, version)
    stem = os.path.join(d, 'stems', 'htdemucs', label + '_Drums.wav')
    write(stem, b'RIFFdrums' * 50, 1700000000)
    srcs = [{'role': r, 'path': p} for p, r in inputs] + [{'role': 'DRUMS', 'path': stem},
                                                         {'role': 'MIX2', 'path': ''}]
    write(os.path.join(d, 'analysis.json'), json.dumps({'name': label, 'duration': 12.5, 'sources': srcs}))
    write(os.path.join(d, 'job.json'), json.dumps({
        'inputs': [{'path': p, 'role': r, 'use': True} for p, r in inputs], 'out_dir': d, 'cache_key': key,
        'sep_site': os.path.join(os.path.dirname(os.path.dirname(lib)), 'Library', 'Application Support', 'Mixxer',
                                 'runtime', 'site')}))
    write(os.path.join(d, 'cache_key.txt'), key)
    write(os.path.join(d, 'stems', 'stems_htdemucs.json'), json.dumps({'stems': [['DRUMS', stem]], 'info': {}}))
    write(os.path.join(d, 'arrays.npz'), b'\x00binary ' + d.encode() + b' stays as it is')
    if kept:
        k = os.path.join(d, 'analyses', hashlib.sha1(key.encode()).hexdigest()[:12])
        write(os.path.join(k, 'cache_key.txt'), key)
        write(os.path.join(k, 'analysis.json'), json.dumps({'name': label, 'sources': srcs}))
    return d, h, key


def run(args, home):
    env = dict(os.environ, HOME=home)
    r = subprocess.run([sys.executable, TOOL] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                       universal_newlines=True)
    return r.returncode, r.stdout


def scenario(tag, old_home, new_home):
    lib = os.path.join(old_home, 'Music', 'Mixxer')
    old_pkg = os.path.join(old_home, 'Desktop', 'Mixxer')
    mix = os.path.join(old_home, 'Downloads', 'Song é One (Live).mp3')        # (an accent: JSON writes é)
    write(mix, b'ID3 one ' * 100, 1690000000)
    st1 = os.path.join(old_pkg, 'Unison', 'Uni Bass.wav')
    st2 = os.path.join(old_pkg, 'Unison', 'Uni Drums.wav')
    write(st1, b'RIFF bass' * 30, 1680000000)
    write(st2, b'RIFF drums' * 31, 1680000001)
    mix3 = os.path.join(old_home, 'Downloads', 'Old Song.wav')
    write(mix3, b'RIFF old ' * 20, 1670000000)
    d1, h1, k1 = make_song(lib, 'Song  One (Live)', [(mix, 'MIX')])
    d2, h2, k2 = make_song(lib, 'Uni Bass', [(st1, 'BASS'), (st2, 'DRUMS')], version='v6', kept=False)
    d3, h3, k3 = make_song(lib, 'Old Song', [(mix3, 'MIX')], stale=True)
    write(os.path.join(lib, 'Presets', 'My Look.json'), '{"look": 1}')
    write(os.path.join(lib, '_shots', 'a', 'x.png'), b'png')
    # ---- pack (as the package is packed)
    pkg = os.path.join(ROOT, tag, 'transfer', 'Mixxer')
    shutil.copytree(lib, os.path.join(pkg, 'Songs', 'library'))
    for f in (st1, st2):
        os.makedirs(os.path.join(pkg, 'Unison'), exist_ok=True)
        shutil.copy2(f, os.path.join(pkg, 'Unison', os.path.basename(f)))
    for f in (mix, mix3):
        os.makedirs(os.path.join(pkg, 'Songs', 'sources'), exist_ok=True)
        shutil.copy2(f, os.path.join(pkg, 'Songs', 'sources', os.path.basename(f)))
    write(os.path.join(pkg, 'Settings', 'look_prompts.json'), '{"p": 1}')
    rc, out = run(['--make-manifest', lib, os.path.join(pkg, 'Songs', 'songs.json'), '--package-root', old_pkg],
                  old_home)
    man = json.load(open(os.path.join(pkg, 'Songs', 'songs.json')))
    by = {s['folder']: s for s in man['songs']}
    check(tag + ': the manifest lists the three songs, the two other folders, the home they came from',
          rc == 0 and len(man['songs']) == 3 and sorted(man['other']) == ['Presets', '_shots'] and
          man['from_home'] == old_home, out)
    check(tag + ': a song whose audio still matches its name is marked so; one whose audio changed is not',
          by[os.path.basename(d1)]['hash_ok'] and by[os.path.basename(d2)]['hash_ok'] and
          not by[os.path.basename(d3)]['hash_ok'], {k: v['hash_ok'] for k, v in by.items()})
    check(tag + ': audio in the Mixxer folder keeps its place in the package, other audio goes to Songs/sources',
          by[os.path.basename(d2)]['inputs'][0]['package'] == 'Unison/Uni Bass.wav' and
          by[os.path.basename(d1)]['inputs'][0]['package'].startswith('Songs/sources/'), by)
    # ---- the Mac it came from: nothing to do
    rc, out = run(['--package', pkg, '--dry-run'], old_home)
    check(tag + ': on the Mac the songs came from it does nothing', rc == 0 and 'nothing to do for the songs' in out,
          out)
    # ---- this Mac
    rc, out = run(['--package', pkg, '--dry-run'], new_home)
    check(tag + ': a dry run writes nothing', rc == 0 and not os.path.exists(os.path.join(new_home, 'Music')), out)
    rc, out = run(['--package', pkg], new_home)
    nlib = os.path.join(new_home, 'Music', 'Mixxer')
    nmix = os.path.join(nlib, '_sources', os.path.basename(mix))
    check(tag + ': the audio is in ~/Music/Mixxer/_sources with its time kept', rc == 0 and os.path.isfile(nmix) and
          int(os.path.getmtime(nmix)) == 1690000000 and
          os.path.isfile(os.path.join(nlib, '_sources', 'Uni Bass.wav')), out)
    nh1 = sha([(nmix, os.path.getsize(nmix), 1690000000)])
    nd1 = os.path.join(nlib, 'Song  One (Live) %s' % nh1[:8])
    check(tag + ': the song folder has the name Mixxer gives it here', os.path.isdir(nd1), sorted(os.listdir(nlib)))
    if os.path.isdir(nd1):
        key = open(os.path.join(nd1, 'cache_key.txt')).read()
        a = json.load(open(os.path.join(nd1, 'analysis.json')))
        j = json.load(open(os.path.join(nd1, 'job.json')))
        lst = json.load(open(os.path.join(nd1, 'stems', 'stems_htdemucs.json')))
        check(tag + ': its cache key starts with the new hash, the rest as it was',
              key == nh1 + k1[len(h1):], key)
        check(tag + ': analysis.json points at audio that is there (the mix and the stem)',
              [s['path'] for s in a['sources']] == [nmix, os.path.join(nd1, 'stems', 'htdemucs',
                                                                          'Song  One (Live)_Drums.wav'), ''] and
              all(os.path.exists(s['path']) for s in a['sources'] if s['path']), a['sources'])
        check(tag + ': job.json and the stem listing too; other paths under the old home are under this one',
              j['inputs'][0]['path'] == nmix and j['out_dir'] == nd1 and j['cache_key'] == key and
              j['sep_site'] == os.path.join(new_home, 'Library', 'Application Support', 'Mixxer', 'runtime', 'site')
              and lst['stems'][0][1] == a['sources'][1]['path'], (j, lst))
        kept = os.listdir(os.path.join(nd1, 'analyses'))
        check(tag + ': the kept analysis is under its new key\'s name',
              kept == [hashlib.sha1(key.encode()).hexdigest()[:12]] and
              open(os.path.join(nd1, 'analyses', kept[0], 'cache_key.txt')).read() == key, kept)
        check(tag + ': binary files are not touched',
              open(os.path.join(nd1, 'arrays.npz'), 'rb').read() == open(os.path.join(d1, 'arrays.npz'), 'rb').read())
        left = []
        inside = new_home.startswith(old_home + '/')
        for root, _d, files in os.walk(nlib):
            for f in files:
                if not f.endswith(('.json', '.txt')):
                    continue
                t = open(os.path.join(root, f), encoding='utf-8').read()
                rel = os.path.relpath(os.path.join(root, f), nlib)
                if h1 in t:
                    left.append((rel, 'the old hash'))
                if old_home in (t.replace(new_home, '') if inside else t):
                    left.append((rel, 'the old home'))
                if inside and (new_home + new_home[len(old_home):]) in t:
                    left.append((rel, 'translated twice'))
        check(tag + ': no path of the old Mac is left, and none was translated twice', not left, left[:6])
    e2 = [(os.path.join(nlib, '_sources', 'Uni Bass.wav'), os.path.getsize(st1), 1680000000),
          (os.path.join(nlib, '_sources', 'Uni Drums.wav'), os.path.getsize(st2), 1680000001)]
    nd2 = os.path.join(nlib, 'Uni Bass %s' % sha(e2)[:8])
    check(tag + ': a song made from stems: renamed from all of them', os.path.isdir(nd2), sorted(os.listdir(nlib)))
    nd3 = os.path.join(nlib, os.path.basename(d3))
    check(tag + ': the song whose audio had changed keeps its old name, its paths still written for this Mac',
          os.path.isdir(nd3) and json.load(open(os.path.join(nd3, 'analysis.json')))['sources'][0]['path'] ==
          os.path.join(nlib, '_sources', 'Old Song.wav'), sorted(os.listdir(nlib)))
    check(tag + ': it says which songs open at once and which are analysed again',
          out.count('analysed again on the first drop') == 2 and
          ('~/Music/Mixxer/_sources/' + os.path.basename(nmix)) in out and '+ Uni Drums.wav' in out, out)
    check(tag + ': the My Look, the other folder and the settings file are copied',
          os.path.isfile(os.path.join(nlib, 'Presets', 'My Look.json')) and
          os.path.isfile(os.path.join(nlib, '_shots', 'a', 'x.png')) and
          os.path.isfile(os.path.join(new_home, 'Library', 'Application Support', 'Mixxer', 'look_prompts.json')), out)
    rep = json.load(open(os.path.join(pkg, 'Songs', 'installed_on_this_mac.json')))
    check(tag + ': the report is kept in the folder', len(rep['songs']) == 3 and rep['home'] == new_home, rep)
    # ---- again: nothing changes; a My Look of the same name on this Mac is left alone
    write(os.path.join(nlib, 'Presets', 'My Look.json'), '{"look": "mine"}')
    before = sorted(os.listdir(nlib))
    rc, out = run(['--package', pkg], new_home)
    check(tag + ': a second run leaves everything as it is', rc == 0 and sorted(os.listdir(nlib)) == before and
          out.count('there already') >= 5 and
          open(os.path.join(nlib, 'Presets', 'My Look.json')).read() == '{"look": "mine"}', out)
    check(tag + ': nothing in the package was changed but the report', sorted(os.listdir(os.path.join(
        pkg, 'Songs', 'library'))) == sorted(os.listdir(lib)) and
        open(os.path.join(pkg, 'Songs', 'library', os.path.basename(d1), 'cache_key.txt')).read() == k1)


try:
    scenario('another home', os.path.join(ROOT, 'a', 'Users', 'fx'), os.path.join(ROOT, 'a', 'Users', 'studio'))
    scenario('a home inside the old one', os.path.join(ROOT, 'b', 'Users', 'fx'),
             os.path.join(ROOT, 'b', 'Users', 'fx', 'Desktop', 'scratch', 'home'))
except Exception:
    import traceback
    traceback.print_exc()
    check('the test ran through', False)
print('SETUPTEST DONE %d/%d' % (sum(CHECKS), len(CHECKS)), flush=True)
sys.exit(0 if all(CHECKS) else 1)
