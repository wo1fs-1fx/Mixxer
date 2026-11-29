"""Plain Python (no Blender): the stem splitter and beat tracker packed into Mixxer.app (v31) - where paths.py looks
for them and how it links the packed weights, in a fake app and a fake home:

    python3 test_pack.py <src>        (src: the folder that holds the mixxer package)

The app's copy is used when your own runtime lacks one (a half install of yours too), yours wins when you have it;
torch_home is always yours, the app's weights linked into it (re-linked when the app moves, your own files kept).
Prints OK / FAIL per check and ALL True / False.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

SRC = sys.argv[1]
t = tempfile.mkdtemp()
def mk(p):
    os.makedirs(p, exist_ok=True); return p
def touch(p, data=b'x'):
    mk(os.path.dirname(p)); open(p, 'wb').write(data)
def bundle(appname):
    app = os.path.join(t, appname, 'Contents')
    pkg = os.path.join(app, 'Resources', '5.2', 'scripts', 'startup', 'bl_app_templates_system', 'Mixxer', 'src', 'mixxer')
    mk(pkg); shutil.copy(os.path.join(SRC, 'mixxer', 'paths.py'), pkg)
    rt = os.path.join(app, 'Resources', 'mixxer_runtime')
    for d in ('site/torch', 'site/demucs', 'site_beats/beat_this'):
        mk(os.path.join(rt, d))
    touch(os.path.join(rt, 'torch_home/hub/checkpoints/955717e8-8726e21a.th'))
    touch(os.path.join(rt, 'torch_home/hub/checkpoints/beat_this-final0.ckpt'))
    return pkg, rt
def load(pkg, home):
    code = ("import importlib.util, json, os, sys; s = importlib.util.spec_from_file_location('p', %r); "
            "p = importlib.util.module_from_spec(s); s.loader.exec_module(p); "
            "r = dict(bundled=p.BUNDLED, site=p.SITE, beats=p.SITE_BEATS, th=p.TORCH_HOME, split=p.splitter_installed(), "
            "sb=p.splitter_bundled(), bb=p.beats_bundled(), bt=p.beat_this_installed(), mp=p.models_present(), "
            "ck=p.beats_checkpoint()); r['links'] = p.link_bundled(); r['links2'] = p.link_bundled(); "
            "r['bt2'] = p.beat_this_installed(); print(json.dumps(r))" % os.path.join(pkg, 'paths.py'))
    env = dict(os.environ, HOME=home); env.pop('MX_BUNDLED_RUNTIME', None)
    out = subprocess.run([sys.executable, '-I', '-c', code], env=env, capture_output=True, text=True)
    if out.returncode: print(out.stderr); raise SystemExit(1)
    return json.loads(out.stdout)
home = mk(os.path.join(t, 'home'))
pkg, rt = bundle('Mixxer.app')
r = load(pkg, home)
print(json.dumps(r, indent=0)[:900])
ok = []
ok.append(('site bundled', r['site'] == os.path.join(rt, 'site')))
ok.append(('beats bundled', r['beats'] == os.path.join(rt, 'site_beats')))
uth = os.path.join(home, 'Library/Application Support/Mixxer/runtime/torch_home')
ok.append(('torch_home yours', r['th'] == uth))
ok.append(('installed', r['split'] and r['sb'] and r['bb'] and r['bt'] and r['bt2']))
ok.append(('htdemucs seen', r['mp']['htdemucs'] and not r['mp']['htdemucs_6s']))
ok.append(('two links then none', r['links'] == 2 and r['links2'] == 0))
lk = os.path.join(uth, 'hub/checkpoints/955717e8-8726e21a.th')
ok.append(('link resolves', os.path.islink(lk) and os.readlink(lk).startswith(rt)))
# the app moves: links re-pointed
os.rename(os.path.join(t, 'Mixxer.app'), os.path.join(t, 'Moved.app'))
pkg2 = pkg.replace('Mixxer.app', 'Moved.app'); rt2 = rt.replace('Mixxer.app', 'Moved.app')
r2 = load(pkg2, home)
ok.append(('moved: relinked', r2['links'] == 2 and os.readlink(lk).startswith(rt2) and os.path.exists(lk)))
# your own download is kept
os.remove(lk); touch(lk, b'mine')
r3 = load(pkg2, home)
ok.append(('own file kept', open(lk, 'rb').read() == b'mine' and not os.path.islink(lk) and r3['links'] == 0))
# your own install wins
usite = os.path.join(home, 'Library/Application Support/Mixxer/runtime/site')
mk(os.path.join(usite, 'torch')); mk(os.path.join(usite, 'demucs'))
r4 = load(pkg2, home)
ok.append(('own site wins', r4['site'] == usite and not r4['sb'] and r4['bb']))
# a half install of yours (no demucs) -> the app's
shutil.rmtree(os.path.join(usite, 'demucs'))
r5 = load(pkg2, home)
ok.append(('half install -> app', r5['site'] == os.path.join(rt2, 'site')))
for k, v in ok: print('OK ' if v else 'FAIL', k)
print('ALL', all(v for _, v in ok))
