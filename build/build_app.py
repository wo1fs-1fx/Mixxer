"""Build Mixxer.app from the installed Blender (macOS). Run with any Python 3 (Blender's own works):

    python3 build/build_app.py [--blender /Applications/Blender.app] [--out ~/Desktop/Mixxer/Mixxer.app] [--test]

(--test: "Mixxer Test" in _work/test_app, its own bundle id, not registered and no preferences set up: for GUI tests
of unfinished work, so Mixxer.app stays as it is.)

1. copies Blender.app (ditto) -> Mixxer.app
2. Info.plist: name/id/icon Mixxer, no .blend file claims (your Blender stays the .blend app)
3. Contents/MacOS/Mixxer: the launcher (own settings folder + --app-template Mixxer), compiled with clang;
   Contents/MacOS/mixxer-audiotap: the live audio helper (Stream Audio from This Mac)
4. the Mixxer app template (+ the mixxer package and startup.blend) into the bundled scripts; other templates out
5. icon (iconutil) and splash
6. packs the stem splitter and the beat tracker: your runtime's site, site_beats and torch_home (about 1.3 GB) into
   Contents/Resources/mixxer_runtime, so the app splits stems and tracks beats on any Mac with nothing to install
   (paths.py looks there when your own runtime lacks them; --no-runtime leaves them out); and Mixxer's own default
   preferences (Contents/Resources/mixxer_userpref.blend: no splash or Quick Setup screen, Cycles on the GPU), which
   the launcher copies into a Mac's Mixxer settings folder the first time
7. byte-compiles every Python file in the bundle with Blender's Python, as unchecked-hash .pyc (used as they are:
   nothing is ever written into the app, so it stays as signed on any Mac), ad-hoc signs the bundle, registers it
   with LaunchServices
"""
import argparse
import glob
import json
import os
import plistlib
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TESTED_BLENDER = '5.2.2'                  # the code's workarounds are for this series: a newer one needs testing
RUNTIME = os.path.expanduser('~/Library/Application Support/Mixxer/runtime')
PACK = (('site', ('torch', 'demucs')), ('site_beats', ('beat_this',)), ('torch_home', ('hub/checkpoints',)))


def sh(*cmd, check=True):
    print('$', ' '.join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.stdout.strip():
        print(r.stdout.strip()[-2000:])
    if r.returncode != 0:
        print(r.stderr.strip()[-2000:])
        if check:
            raise SystemExit('failed: %s' % ' '.join(cmd))
    return r


def make_icns(png, out_icns, work):
    iconset = os.path.join(work, 'Mixxer.iconset')
    shutil.rmtree(iconset, ignore_errors=True)
    os.makedirs(iconset)
    for s in (16, 32, 128, 256, 512):
        sh('sips', '-z', str(s), str(s), png, '--out', os.path.join(iconset, 'icon_%dx%d.png' % (s, s)))
        sh('sips', '-z', str(2 * s), str(2 * s), png, '--out', os.path.join(iconset, 'icon_%dx%d@2x.png' % (s, s)))
    sh('iconutil', '-c', 'icns', iconset, '-o', out_icns)


def _du(path):
    total, n = 0, 0
    for root, _, files in os.walk(path):
        for f in files:
            p = os.path.join(root, f)
            if not os.path.islink(p):
                total += os.path.getsize(p)
                n += 1
    return total, n


def pack_runtime(src, dst):
    """Your runtime's site, site_beats and torch_home -> the app's mixxer_runtime (site folders with ditto, the
    weights copied through any link so the app never points outside itself), with a manifest. A folder that is
    missing or lacks its packages is left out with a warning: the app then asks to install it, as before."""
    os.makedirs(dst, exist_ok=True)
    man = {'built': time.strftime('%Y-%m-%d %H:%M:%S'), 'source': src, 'folders': {}}
    for name, need in PACK:
        s = os.path.join(src, name)
        if not all(os.path.isdir(os.path.join(s, n)) for n in need):
            print('PACK_SKIPPED %s: %s lacks %s' % (name, s, ', '.join(need)), flush=True)
            continue
        d = os.path.join(dst, name)
        if name == 'torch_home':
            shutil.copytree(s, d, symlinks=False, ignore=shutil.ignore_patterns('*.partial', 'tmp*', '.DS_Store'))
        else:
            sh('ditto', s, d)
        size, n = _du(d)
        man['folders'][name] = {'bytes': size, 'files': n}
        if name == 'torch_home':
            man['folders'][name]['weights'] = sorted(os.listdir(os.path.join(d, 'hub', 'checkpoints')))
        print('PACKED %s: %.0f MB, %d files' % (name, size / 1e6, n), flush=True)
    try:
        ver = {}
        exec(open(os.path.join(dst, 'site', 'torch', 'version.py')).read(), ver)
        man['torch'] = ver.get('__version__')
    except Exception:
        pass
    with open(os.path.join(dst, 'manifest.json'), 'w') as f:
        json.dump(man, f, indent=1)
    return man['folders']


def default_prefs(blender_app, dst, work):
    """Mixxer's default preferences (build/make_userprefs.py in a scratch settings folder, with the Blender the app
    is made from: same version, its signature untouched) -> dst."""
    cfg = os.path.join(work, 'prefs', 'Mixxer')
    shutil.rmtree(cfg, ignore_errors=True)
    for sub in ('config', 'scripts', 'datafiles', 'extensions'):
        os.makedirs(os.path.join(cfg, sub), exist_ok=True)
    env = dict(os.environ, BLENDER_USER_RESOURCES=cfg, BLENDER_USER_CONFIG=os.path.join(cfg, 'config'),
               BLENDER_USER_SCRIPTS=os.path.join(cfg, 'scripts'), BLENDER_USER_DATAFILES=os.path.join(cfg, 'datafiles'),
               BLENDER_USER_EXTENSIONS=os.path.join(cfg, 'extensions'))
    r = subprocess.run([os.path.join(blender_app, 'Contents', 'MacOS', 'Blender'), '-b', '--factory-startup',
                        '--python', os.path.join(HERE, 'make_userprefs.py')], env=env, capture_output=True, text=True)
    made = os.path.join(cfg, 'config', 'userpref.blend')
    if os.path.exists(made):
        shutil.copy2(made, dst)
        print('DEFAULT_PREFS', dst, flush=True)
    else:
        print('DEFAULT_PREFS_FAILED', [ln for ln in r.stdout.splitlines() if 'USERPREF' in ln or 'rror' in ln][-5:],
              r.stderr[-500:], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--blender', default='/Applications/Blender.app')
    ap.add_argument('--out', default=os.path.join(ROOT, 'Mixxer.app'))
    ap.add_argument('--startup', default=os.path.join(ROOT, 'app_template', 'Mixxer', 'startup.blend'))
    ap.add_argument('--test', action='store_true',
                    help='a test build, "Mixxer Test" (its own bundle id, in _work/test_app unless --out says '
                         'otherwise): not registered with Launch Services and no preferences set up, so GUI tests of '
                         'unfinished work leave Mixxer.app as it is')
    ap.add_argument('--runtime', default=RUNTIME,
                    help='the runtime folder to pack (site, site_beats, torch_home); default: yours')
    ap.add_argument('--no-runtime', action='store_true', help='leave the stem splitter and beat tracker out')
    ap.add_argument('--any-blender', action='store_true', help='build on another Blender series anyway (untested)')
    a = ap.parse_args()
    t0 = time.time()
    if a.test and a.out == os.path.join(ROOT, 'Mixxer.app'):
        a.out = os.path.join(ROOT, '_work', 'test_app', 'Mixxer Test.app')
    src_app, out = a.blender, os.path.abspath(os.path.expanduser(a.out))
    if a.test and os.path.abspath(out) == os.path.abspath(os.path.join(ROOT, 'Mixxer.app')):
        sys.exit('--test never replaces Mixxer.app')
    plist = os.path.join(src_app, 'Contents', 'Info.plist')
    if not os.path.isfile(plist):
        sys.exit('No Blender at %s. Install Blender %s, or point --blender at it.' % (src_app, TESTED_BLENDER))
    with open(plist, 'rb') as f:
        found = plistlib.load(f).get('CFBundleShortVersionString', '?')
    if found != TESTED_BLENDER:
        if found.split('.')[:2] != TESTED_BLENDER.split('.')[:2] and not a.any_blender:
            sys.exit('Mixxer needs Blender %s, but %s is %s. Install %s, or point --blender at it.'
                     % (TESTED_BLENDER, src_app, found, TESTED_BLENDER))
        print('WARNING: Mixxer was tested with Blender %s; this one is %s' % (TESTED_BLENDER, found), flush=True)
    work = os.path.join(ROOT, '_work', 'build_app')
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    stage = os.path.join(work, 'Mixxer Test.app' if a.test else 'Mixxer.app')
    if os.path.exists(stage):
        shutil.rmtree(stage)
    # 1 copy
    sh('ditto', src_app, stage)
    sh('xattr', '-dr', 'com.apple.quarantine', stage, check=False)
    C = os.path.join(stage, 'Contents')
    ver = sorted(d for d in os.listdir(os.path.join(C, 'Resources')) if d[:1].isdigit())[-1]
    R = os.path.join(C, 'Resources', ver)
    # 2 Info.plist
    pl = os.path.join(C, 'Info.plist')
    d = plistlib.load(open(pl, 'rb'))
    bver = d.get('CFBundleShortVersionString', ver)
    d.update({'CFBundleName': 'Mixxer', 'CFBundleDisplayName': 'Mixxer', 'CFBundleExecutable': 'Mixxer',
              'CFBundleIdentifier': 'com.mixxer.app', 'CFBundleIconFile': 'Mixxer.icns',
              'CFBundleShortVersionString': '1.0', 'CFBundleVersion': '1.0.0',
              'CFBundleGetInfoString': 'Mixxer 1.0 (Blender %s)' % bver,
              'NSHumanReadableCopyright': 'Mixxer, built on Blender %s (GPL). Not an official Blender project.' % bver,
              'NSMicrophoneUsageDescription': 'Mixxer listens to an input device (a microphone, an audio '
                                              'interface, BlackHole or Loopback) when you stream it into the '
                                              'visualizers. Nothing is recorded.',
              'NSAudioCaptureUsageDescription': 'Mixxer listens to what this Mac is playing (SoundCloud, YouTube, '
                                                'Spotify ...) when you stream it into the visualizers. Nothing is '
                                                'recorded.',
              'LSApplicationCategoryType': 'public.app-category.music'})
    for k in ('CFBundleIconName', 'CFBundleDocumentTypes', 'UTExportedTypeDeclarations', 'UTImportedTypeDeclarations'):
        d.pop(k, None)
    if a.test:
        d.update({'CFBundleName': 'Mixxer Test', 'CFBundleDisplayName': 'Mixxer Test',
                  'CFBundleIdentifier': 'com.mixxer.app.test',
                  'CFBundleGetInfoString': 'Mixxer Test build (Blender %s)' % bver})
    plistlib.dump(d, open(pl, 'wb'))
    # no second Quick Look thumbnailer for .blend files
    shutil.rmtree(os.path.join(C, 'PlugIns'), ignore_errors=True)
    # 3 launcher
    sh('clang', '-O2', '-mmacosx-version-min=11.0', '-o', os.path.join(C, 'MacOS', 'Mixxer'),
       os.path.join(ROOT, 'launcher', 'mixxer_launcher.c'))
    # 3b the live audio helper (Stream Audio from This Mac: a Core Audio process tap, macOS 14.2+)
    sh('clang', '-O2', '-fobjc-arc', '-Wall', '-mmacosx-version-min=14.2', '-framework', 'Foundation',
       '-framework', 'CoreAudio', '-framework', 'AudioToolbox', '-o', os.path.join(C, 'MacOS', 'mixxer-audiotap'),
       os.path.join(ROOT, 'launcher', 'mixxer_audiotap.m'))
    # 4 template
    tpl_root = os.path.join(R, 'scripts', 'startup', 'bl_app_templates_system')
    for t in os.listdir(tpl_root):
        shutil.rmtree(os.path.join(tpl_root, t), ignore_errors=True)
    tpl = os.path.join(tpl_root, 'Mixxer')
    shutil.copytree(os.path.join(ROOT, 'app_template', 'Mixxer'), tpl,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store', 'startup.blend1'))
    shutil.copytree(os.path.join(ROOT, 'src', 'mixxer'), os.path.join(tpl, 'src', 'mixxer'),
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    if os.path.exists(a.startup) and not os.path.exists(os.path.join(tpl, 'startup.blend')):
        shutil.copy2(a.startup, os.path.join(tpl, 'startup.blend'))
    # 5 icon + splash
    br = os.path.join(ROOT, 'branding')
    if os.path.exists(os.path.join(br, 'Mixxer_1024.png')):
        make_icns(os.path.join(br, 'Mixxer_1024.png'), os.path.join(C, 'Resources', 'Mixxer.icns'), work)
    for f in ('splash.png', 'splash_2x.png'):
        if os.path.exists(os.path.join(br, f)):
            shutil.copy2(os.path.join(br, f), os.path.join(tpl, f))
    if os.path.exists(os.path.join(br, 'splash_2x.png')):
        shutil.copy2(os.path.join(br, 'splash_2x.png'), os.path.join(C, 'Resources', 'mixxer_splash.png'))
    # 6 the stem splitter and beat tracker, and the default preferences
    packed = {} if a.no_runtime else pack_runtime(a.runtime, os.path.join(C, 'Resources', 'mixxer_runtime'))
    default_prefs(a.blender, os.path.join(C, 'Resources', 'mixxer_userpref.blend'), work)
    # 7 compile, sign, register
    py = (glob.glob(os.path.join(R, 'python', 'bin', 'python3.[0-9]*')) or [sys.executable])[0]
    dirs = [tpl] + [os.path.join(C, 'Resources', 'mixxer_runtime', k) for k in ('site', 'site_beats') if k in packed]
    t1 = time.time()
    r = sh(py, '-I', '-m', 'compileall', '-q', '-f', '-j', '0', '--invalidation-mode', 'unchecked-hash', *dirs,
           check=False)
    if r.returncode != 0:             # (some packages ship files that are not meant to compile: pip skips them too)
        print('compileall: some files did not compile (exit %d)' % r.returncode)
    print('COMPILED %s in %.0f s' % (', '.join(os.path.basename(d) for d in dirs), time.time() - t1), flush=True)
    sh('codesign', '--force', '--deep', '--sign', '-', stage)
    r = sh('codesign', '--verify', '--deep', '--strict', stage, check=False)
    print('CODESIGN_VERIFY', 'ok' if r.returncode == 0 else 'exit %d: %s' % (r.returncode, r.stderr.strip()[-300:]),
          flush=True)
    if os.path.exists(out):
        shutil.rmtree(out)  # the previous build of this same app
    os.rename(stage, out)
    if a.test:
        size = sh('du', '-sh', out).stdout.split()[0]
        print('BUILD_DONE %s (%s, a test build) in %.0f s' % (out, size, time.time() - t0), flush=True)
        return
    sh('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister',
       '-f', out, check=False)
    sh('touch', out)
    # Mixxer's own preferences (no first-run Quick Setup; Cycles on the Metal GPU): the launcher copies the app's
    # default ones the first time it starts; this sets them up on the build Mac straight away
    cfg = os.path.expanduser('~/Library/Application Support/Mixxer/blender')
    # Blender ignores BLENDER_USER_* folders that don't exist (and then uses your own Blender's): create them first
    for sub in ('config', 'scripts', 'datafiles', 'extensions'):
        os.makedirs(os.path.join(cfg, sub), exist_ok=True)
    bundled_prefs = os.path.join(out, 'Contents', 'Resources', 'mixxer_userpref.blend')
    if not os.path.exists(os.path.join(cfg, 'config', 'userpref.blend')) and os.path.exists(bundled_prefs):
        shutil.copy2(bundled_prefs, os.path.join(cfg, 'config', 'userpref.blend'))
        print('USERPREF copied the app\'s default preferences')
    elif not os.path.exists(os.path.join(cfg, 'config', 'userpref.blend')):
        env = dict(os.environ, BLENDER_USER_RESOURCES=cfg, BLENDER_USER_CONFIG=os.path.join(cfg, 'config'),
                   BLENDER_USER_SCRIPTS=os.path.join(cfg, 'scripts'),
                   BLENDER_USER_DATAFILES=os.path.join(cfg, 'datafiles'),
                   BLENDER_USER_EXTENSIONS=os.path.join(cfg, 'extensions'))
        r = subprocess.run([os.path.join(out, 'Contents', 'MacOS', 'Blender'), '-b', '--factory-startup', '--python',
                            os.path.join(HERE, 'make_userprefs.py')], env=env, capture_output=True, text=True)
        print([l for l in r.stdout.splitlines() if 'USERPREF' in l or 'rror' in l])
    size = sh('du', '-sh', out).stdout.split()[0]
    print('BUILD_DONE %s (%s) in %.0f s' % (out, size, time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
