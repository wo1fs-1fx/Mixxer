#!/usr/bin/env python3
"""Put what travelled with the Mixxer folder where Mixxer looks for it on THIS Mac.

    "Set up this Mac.command"          (double-click; it runs this file with Mixxer's own Python)
    python3 agent/setup_this_mac.py [--dry-run]

What it does, and nothing else (it copies; nothing is moved out of the Mixxer folder, nothing is overwritten):

  songs      Songs/library/<song folder>   ->  ~/Music/Mixxer/<song folder>
             the audio each song was made from  ->  ~/Music/Mixxer/_sources/
             An analysed song remembers where its audio was on the Mac it came from. Here the paths are written
             again for this Mac (in the folder's .json and .txt files), and the folder gets the name Mixxer would
             give it here, so dragging the song's audio file into Mixxer finds its analysis instead of making it
             again. Songs analysed by the Mixxer of today open at once; ones from older versions are analysed
             again on the first drop, with their stems kept.
  My Looks   Songs/library/Presets/*.json  ->  ~/Music/Mixxer/Presets/   (only names that are not there yet)
  settings   Settings/look_prompts.json    ->  ~/Library/Application Support/Mixxer/   (only if there is none)

Run it again whenever you like: what is already there is left alone. `--dry-run` only says what it would do.
The report is printed and kept as Songs/installed_on_this_mac.json.

For whoever packs the folder (on the Mac the songs come from):
    python3 agent/setup_this_mac.py --make-manifest LIBRARY OUT.json --package-root DIR
        [--map /Users/you/Downloads=/other/mount ...]    read files through another mount (the hash still uses
                                                         the path on the left)
writes Songs/songs.json: every song folder, the audio it was made from (path, size, time) and whether its name
still matches that audio."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)


def say(*a):
    print('SETUP', *a, flush=True)


def slug(name):                                         # (as mixxer/paths.py)
    s = re.sub(r'[^A-Za-z0-9 _\-\.\(\)]+', '', name).strip()
    return (s or 'song')[:60]


def song_hash(entries):
    """entries: [(the path as Mixxer will see it, size, whole seconds of its time)] -> sha1 hex (paths.song_dir)."""
    h = hashlib.sha1()
    for p, size, mtime in sorted(entries):
        h.update(('%s|%d|%d' % (p, size, mtime)).encode())
    return h.hexdigest()


def folder_name(paths, h):
    base = os.path.splitext(os.path.basename(sorted(paths, key=len)[0]))[0]
    return '%s %s' % (slug(base), h[:8])


def read_json(p):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# ================================================================================================ packing side
def make_manifest(library, out, package_root, maps, from_home):
    def real(p):                                        # where to read the file from on this machine
        for old, new in maps:
            if p == old or p.startswith(old.rstrip('/') + '/'):
                return new.rstrip('/') + p[len(old.rstrip('/')):]
        return p
    lib_real = real(library)
    songs, other, used = [], [], {}
    for d in sorted(os.listdir(lib_real)):
        full = os.path.join(lib_real, d)
        if not os.path.isdir(full):
            continue
        a = read_json(os.path.join(full, 'analysis.json'))
        if a is None:
            other.append(d)
            continue
        job = read_json(os.path.join(full, 'job.json')) or {}
        ins = [i.get('path') for i in (job.get('inputs') or []) if i.get('use', True) and i.get('path')]
        if not ins:                                     # (no import record: the audio outside the folder)
            ins = [s['path'] for s in a.get('sources', []) if s.get('path') and
                   not s['path'].startswith(os.path.join(library, d) + '/')]
        try:
            with open(os.path.join(full, 'cache_key.txt'), encoding='utf-8') as f:
                key = f.read().strip()
        except OSError:
            key = ''
        entries, inputs = [], []
        for p in ins:
            rp = real(p)
            rec = {'path': p, 'there': os.path.isfile(rp)}
            if rec['there']:
                st = os.stat(rp)
                rec.update(size=st.st_size, mtime=int(st.st_mtime))
                entries.append((os.path.abspath(p), st.st_size, int(st.st_mtime)))
                root = package_root.rstrip('/') + '/'
                if p.startswith(root):
                    rec['package'] = p[len(root):]
                else:
                    name = os.path.basename(p)
                    n = 1
                    while used.get(name, p) != p:       # (two different files of one name)
                        n += 1
                        name = '%d/%s' % (n, os.path.basename(p))
                    used[name] = p
                    rec['package'] = 'Songs/sources/' + name
            inputs.append(rec)
        h_old = key.split('|')[0] if key else ''
        ok = bool(inputs) and all(i['there'] for i in inputs) and song_hash(entries) == h_old and \
            folder_name([i['path'] for i in inputs], h_old) == d
        songs.append({'folder': d, 'name': a.get('name'), 'seconds': round(float(a.get('duration') or 0.0), 1),
                      'key': key, 'key_version': key.split('|')[-1] if key else '', 'hash': h_old, 'hash_ok': ok,
                      'inputs': inputs})
    man = {'made': time.strftime('%Y-%m-%d %H:%M:%S'), 'from_home': from_home.rstrip('/'), 'from_library': library,
           'from_package': package_root.rstrip('/'), 'songs': songs, 'other': other}
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(man, f, indent=1)
    for s in songs:
        say('%-60s %-3s %s %s' % (s['folder'][:60], s['key_version'], 'name matches its audio' if s['hash_ok'] else
                                  'NAME DOES NOT MATCH (kept as it is)',
                                  [i['package'] if i['there'] else 'MISSING ' + i['path'] for i in s['inputs']]))
    say('other folders:', other)
    return 0


# ================================================================================================ this Mac
def copy_tree(src, dst):
    """A folder copied with its times; on a Mac as APFS clones where it can (no extra room on the same disk)."""
    if sys.platform == 'darwin':
        r = subprocess.run(['/bin/cp', '-cRp', src, dst], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode == 0:
            return
        if os.path.exists(dst):
            shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=True)


def copy_file(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if sys.platform == 'darwin':
        r = subprocess.run(['/bin/cp', '-cp', src, dst], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode == 0:
            return
    shutil.copy2(src, dst)


def rewrite(folder, pairs):
    """The old paths in the folder's .json and .txt files written as the new ones, in one pass (the longest first,
    what is put in is not looked at again); the files keep their times. -> how many files changed"""
    table = {}
    for old, new in pairs:
        if not old or old == new:
            continue
        table[old.encode('utf-8')] = new.encode('utf-8')
        eo, en = json.dumps(old)[1:-1], json.dumps(new)[1:-1]         # (as JSON writes a name with accents)
        if eo != old:
            table[eo.encode('utf-8')] = en.encode('utf-8')
    if not table:
        return 0
    rx = re.compile(b'|'.join(re.escape(k) for k in sorted(table, key=len, reverse=True)))
    n = 0
    for root, _dirs, files in os.walk(folder):
        for f in files:
            if not f.lower().endswith(('.json', '.txt')):
                continue
            p = os.path.join(root, f)
            try:
                if os.path.islink(p) or os.path.getsize(p) > 64 * 1024 * 1024:
                    continue
                with open(p, 'rb') as fh:
                    raw = fh.read()
                new = rx.sub(lambda m: table[m.group(0)], raw)
                if new != raw:
                    st = os.stat(p)
                    with open(p + '.tmp', 'wb') as fh:
                        fh.write(new)
                    os.replace(p + '.tmp', p)
                    os.utime(p, (st.st_atime, st.st_mtime))
                    n += 1
            except OSError as e:
                say('  could not rewrite', p, e)
    return n


def install(pkg, dry=False, force=False):
    man = read_json(os.path.join(pkg, 'Songs', 'songs.json'))
    home = os.path.expanduser('~')
    lib = os.path.join(home, 'Music', 'Mixxer')
    report = {'when': time.strftime('%Y-%m-%d %H:%M:%S'), 'home': home, 'library': lib, 'package': pkg,
              'dry_run': dry, 'songs': [], 'looks': [], 'settings': [], 'other': []}
    if man is None:
        say('no Songs/songs.json in %s: no songs travelled with this folder' % pkg)
    else:
        src_lib = os.path.join(pkg, 'Songs', 'library')
        same_mac = os.path.isdir(man['from_library']) and os.path.realpath(man['from_library']) == \
            os.path.realpath(lib) and all(os.path.isdir(os.path.join(lib, s['folder'])) for s in man['songs'])
        if same_mac and not force:
            say('this is the Mac the songs came from (they are all in %s): nothing to do for the songs' % lib)
            report['same_mac'] = True
        else:
            if not dry:
                os.makedirs(lib, exist_ok=True)
            for s in man['songs']:
                report['songs'].append(install_song(pkg, man, s, lib, src_lib, dry))
            for d in man.get('other', []):
                src = os.path.join(src_lib, d)
                if not os.path.isdir(src):
                    continue
                dst = os.path.join(lib, d)
                if d == 'Presets':
                    for f in sorted(os.listdir(src)):
                        if f.startswith('.'):
                            continue
                        there = os.path.exists(os.path.join(dst, f))
                        report['looks'].append({'look': f, 'did': 'there already' if there else 'copied'})
                        if not there and not dry:
                            copy_file(os.path.join(src, f), os.path.join(dst, f))
                elif os.path.exists(dst):
                    report['other'].append({'folder': d, 'did': 'there already'})
                else:
                    report['other'].append({'folder': d, 'did': 'copied'})
                    if not dry:
                        copy_tree(src, dst)
    sdir = os.path.join(pkg, 'Settings')
    app_support = os.path.join(home, 'Library', 'Application Support', 'Mixxer')
    for f in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        if f.startswith('.') or not os.path.isfile(os.path.join(sdir, f)):
            continue
        there = os.path.exists(os.path.join(app_support, f))
        report['settings'].append({'file': f, 'did': 'there already' if there else 'copied'})
        if not there and not dry:
            copy_file(os.path.join(sdir, f), os.path.join(app_support, f))
    # ---- say it
    for r in report['songs']:
        say('%-11s %s' % (r['did'], r['folder']) + (' -> ' + r['as'] if r.get('as') and r['as'] != r['folder']
                                                     else ''))
        for line in r.get('notes', []):
            say('            ' + line)
    for r in report['looks']:
        say('%-11s My Look %s' % (r['did'], r['look']))
    for r in report['other'] + report['settings']:
        say('%-11s %s' % (r['did'], r.get('folder') or r.get('file')))
    drops = [r for r in report['songs'] if r.get('drop')]
    if drops:
        short = lambda q: q.replace(home, '~', 1) if q.startswith(home) else q    # noqa: E731
        say('')
        say('To open a song in Mixxer, drag its audio into the window (a song made from stems: all of them at once):')
        for r in drops:
            say('  %s%s' % (short(r['drop'][0]) if len(r['drop']) == 1 else '%s + %s' % (
                short(r['drop'][0]), ', '.join(os.path.basename(q) for q in r['drop'][1:])),
                '' if r.get('opens_at_once') else '   (from an older Mixxer: analysed again on the first drop)'))
    if not dry and man is not None:
        try:
            with open(os.path.join(pkg, 'Songs', 'installed_on_this_mac.json'), 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=1)
        except OSError as e:
            say('(the report could not be written into the folder: %s)' % e)
    say('DONE' + (' (dry run: nothing was written)' if dry else ''))
    return 0


def install_song(pkg, man, s, lib, src_lib, dry):
    """One song folder into the library of this Mac. -> its line of the report"""
    r = {'folder': s['folder'], 'name': s.get('name'), 'notes': []}
    src = os.path.join(src_lib, s['folder'])
    if not os.path.isdir(src):
        r['did'] = 'not in the package'
        return r
    # where the audio it was made from is on this Mac
    new_paths, entries, complete = {}, [], bool(s['inputs'])
    for i in s['inputs']:
        rel = i.get('package')
        if not rel or not os.path.isfile(os.path.join(pkg, rel)):
            complete = False
            r['notes'].append('its audio did not travel: %s' % os.path.basename(i['path']))
            continue
        there = os.path.join(pkg, rel)
        dst = os.path.join(lib, '_sources', os.path.basename(rel))
        n = 1
        while os.path.exists(dst) and os.path.getsize(dst) != os.path.getsize(there):
            n += 1                                      # (another file of that name is there: beside it)
            dst = os.path.join(lib, '_sources', '%d' % n, os.path.basename(rel))
        if not os.path.exists(dst) and not dry:
            copy_file(there, dst)
        st = os.stat(dst if os.path.exists(dst) else there)
        new_paths[i['path']] = dst
        entries.append((os.path.abspath(dst), st.st_size, int(st.st_mtime)))
    # the name Mixxer gives the folder here
    name = s['folder']
    h_new = ''
    if complete and s.get('hash_ok'):
        h_new = song_hash(entries)
        name = folder_name([e[0] for e in entries], h_new)
    else:
        r['notes'].append('kept under its old name (its audio no longer matched it on the Mac it came from): '
                          'a drop of the audio analyses it again')
    r['as'] = name
    dst_dir = os.path.join(lib, name)
    if new_paths and complete:
        r['drop'] = sorted(new_paths.values())
    r['opens_at_once'] = bool(h_new) and s.get('key_version') == 'v7'
    if os.path.exists(dst_dir):
        r['did'] = 'there already'
        return r
    r['did'] = 'would copy' if dry else 'copied'
    if dry:
        return r
    part = dst_dir + '.setup-part'
    if os.path.exists(part):
        shutil.rmtree(part)                             # (what a run that was stopped left: this script's own)
    copy_tree(src, part)
    old_dir = man['from_library'].rstrip('/') + '/' + s['folder']
    pairs = [(old_dir, dst_dir)] + sorted(new_paths.items())
    if h_new and s.get('hash'):
        pairs.append((s['hash'], h_new))
    pairs += [(man['from_library'].rstrip('/') + '/', lib.rstrip('/') + '/'),
              (man['from_package'].rstrip('/') + '/', pkg.rstrip('/') + '/'),
              (man['from_home'].rstrip('/') + '/', os.path.expanduser('~').rstrip('/') + '/')]
    r['files_rewritten'] = rewrite(part, pairs)
    kept = os.path.join(part, 'analyses')               # (analyses kept for other settings: named after their keys)
    for x in sorted(os.listdir(kept)) if os.path.isdir(kept) else []:
        try:
            with open(os.path.join(kept, x, 'cache_key.txt'), encoding='utf-8') as f:
                want = hashlib.sha1(f.read().strip().encode()).hexdigest()[:12]
            if want != x and not os.path.exists(os.path.join(kept, want)):
                os.rename(os.path.join(kept, x), os.path.join(kept, want))
        except OSError:
            pass
    os.rename(part, dst_dir)
    return r


def main():
    ap = argparse.ArgumentParser(description='Put the songs and settings that travelled with Mixxer in place.')
    ap.add_argument('--package', default=PKG)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='install the songs even on the Mac they came from')
    ap.add_argument('--make-manifest', nargs=2, metavar=('LIBRARY', 'OUT'))
    ap.add_argument('--package-root', default=PKG)
    ap.add_argument('--map', action='append', default=[])
    ap.add_argument('--from-home')
    a = ap.parse_args()
    if a.make_manifest:
        maps = [tuple(m.split('=', 1)) for m in a.map]
        lib = a.make_manifest[0].rstrip('/')
        home = a.from_home or (os.path.dirname(os.path.dirname(lib)) if lib.endswith('/Music/Mixxer') else
                               os.path.expanduser('~'))
        return make_manifest(lib, a.make_manifest[1], a.package_root, maps, home)
    return install(os.path.abspath(a.package), dry=a.dry_run, force=a.force)


if __name__ == '__main__':
    sys.exit(main())
