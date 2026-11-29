#!/usr/bin/env python3
"""The whole road, end to end: an MCP client -> blender-mcp -> the MCP add-on inside Mixxer -> mixxer_kit.

Mixxer has to be up with its MCP add-on awake on the port: the app opened with
'Open Mixxer for Claude', or headless:

    "<...>/Mixxer.app/Contents/MacOS/Mixxer" --app-template Mixxer -b --online-mode \
        --python agent/mcp/mixxer_mcp.py --command blender_mcp --port 9877

Then, with any Python 3:

    python3 agent/tests/mcp_e2e.py <song folder> <out dir> [--port 9877] [--server PATH] [--gui] [--quit]

<song folder>: an analysed song (it is copied into <out dir> and the copy opened). --gui: Mixxer is the app with its
window (the screenshot tools and Undo are tried too). --quit: close that Mixxer at the end (only for a Mixxer this
test started: it does not save).
Prints MXE2E lines, the last 'MXE2E DONE passed/all'; writes <out dir>/mcp_e2e.json. Exit 0 when all pass."""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'mcp'))
from mcp_check import Client, find_server, WHO  # noqa: E402

argv = sys.argv[1:]
SONG0, OUT = argv[0], os.path.abspath(argv[1])
PORT = int(argv[argv.index('--port') + 1]) if '--port' in argv else 9877
SERVER = find_server(argv[argv.index('--server') + 1] if '--server' in argv else None)
GUI, QUIT = '--gui' in argv, '--quit' in argv
KIT = os.path.dirname(HERE)
os.makedirs(OUT, exist_ok=True)
RES = {'checks': [], 'server': SERVER, 'port': PORT, 'gui': GUI}


def log(*a):
    print('MXE2E', *a, flush=True)


def check(name, ok, info=''):
    RES['checks'].append([name, bool(ok), str(info)[:400]])
    log('ok  ' if ok else 'FAIL', name, '' if ok else str(info)[:600])
    return ok


def kit(c, expr, timeout=None):
    """One kit call inside Mixxer -> (ok, what it returned)."""
    code = ('import sys, importlib\nif %r not in sys.path:\n    sys.path.insert(0, %r)\nimport mixxer_kit as mk\n'
            'result = {"r": %s}\n' % (KIT, KIT, expr))
    ok, ans = c.code(code, timeout=timeout)
    r = ans.get('result') if isinstance(ans, dict) else None
    return ok and isinstance(r, dict), (r or {}).get('r') if isinstance(r, dict) else ans


c = None
try:
    if SERVER is None:
        raise RuntimeError('no blender-mcp program found (see mcp_check.py --help)')
    song = os.path.join(OUT, 'song')
    if os.path.exists(song):
        shutil.rmtree(song)
    shutil.copytree(SONG0, song, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'analyses', '_camstrip'))
    t0 = time.time()
    c = Client(SERVER, PORT)
    tools = c.tools()
    RES['server_said'] = [x.strip() for x in c.err if x and 'mixxer-mcp-server' in x][:2]
    log('server:', RES['server_said'][0] if RES['server_said'] else SERVER)
    check('the server answers and lists its tools', 'execute_blender_code' in tools and len(tools) > 15,
          (len(tools), tools[:6]))
    RES['tools'] = tools
    ok, ans = c.code(WHO)
    who = ans.get('result', {}) if isinstance(ans, dict) else {}
    check('it is Mixxer on the other end: its own Blender, its add-on loaded', ok and who.get('mixxer') and
          'Mixxer' in str(who.get('binary')), ans)
    check('the window is there' if GUI else 'a headless Mixxer', ok and who.get('background') is (not GUI), who)
    ok, st = kit(c, 'mk.status()')
    check('the kit loads in it: status()', ok and st and st.get('kit') and 'Mixxer' in st['app']['settings'], st)
    ok, r = kit(c, 'mk.open_song_folder(%r)' % song, timeout=180)
    check('a song opened from its folder', ok and r and r.get('opened'), r)
    ok, r = kit(c, 'mk.put_on("Lattice Isolines")', timeout=180)
    check('a preset put on by its name', ok and r and r.get('put_on') and len(r.get('visualizers', [])) == 2, r)
    ok, cs = kit(c, 'mk.controls()')
    refs = [x['ref'] for x in (cs or {}).get('controls', [])] if ok else []
    check('Preset Settings read: its controls', ok and len(refs) > 20 and 'Colour / Accent' in refs, (ok, refs[:8]))
    ok, r = kit(c, 'mk.set_control("Colour / Accent", "#00ff40")')
    check('a colour changed', ok and r and r.get('now') == '#00ff40', r)
    ok, mo = kit(c, 'mk.moments()')
    drop = (mo or {}).get('first_drop') or 240
    ok, r = kit(c, 'mk.goto(frame=%d)' % drop)
    check('the playhead moved to the drop', ok and r and r.get('frame') == drop, r)
    shot = os.path.join(OUT, 'e2e_shot.png')
    if os.path.exists(shot):
        os.replace(shot, shot + '.old')
    ok, r = kit(c, 'mk.shot(%r, percent=50)' % shot, timeout=240)
    check('a frame rendered small, the output settings back as they were', ok and r and r.get('picture') == shot and
          os.path.isfile(shot) and os.path.getsize(shot) > 20000 and r.get('output_settings_back'), r)
    ok, ans = c.code('raise ValueError("a mistake on purpose")')
    check('a mistake in the code comes back as an error with its message', (not ok) and
          'a mistake on purpose' in json.dumps(ans), ans)
    ok, ans = c.code('import time\ntime.sleep(3)\nresult = {"slept": 3}')
    check('a call that takes a few seconds is waited for', ok and ans.get('result') == {'slept': 3}, ans)
    proj = os.path.join(OUT, 'e2e_project.blend')
    for f in (proj, proj + '1'):
        if os.path.exists(f):
            os.remove(f)
    shutil.rmtree(os.path.join(OUT, 'long'), ignore_errors=True)
    ok, r = kit(c, 'mk.save_project(%r)' % proj)
    ok2, r2 = kit(c, 'mk.long_render(out=%r, start=%d, end=%d, percent=25, chunk=3, min_free_gb=1)'
                  % (os.path.join(OUT, 'long'), drop, drop + 5), timeout=120)
    st, t1 = {}, time.time()
    while ok and ok2 and (r2 or {}).get('started') and time.time() - t1 < 240:
        time.sleep(3.0)
        ok3, st = kit(c, 'mk.long_render_status(out=%r)' % os.path.join(OUT, 'long'))
        if not ok3 or not (st or {}).get('running'):
            break
    check('a long render started from inside Mixxer: in chunks, in the background, the video there at the end',
          ok and ok2 and (r2 or {}).get('started') and (st or {}).get('video') and
          os.path.getsize(st['video']) > 10000 and st.get('frames_there') == 6, (r, r2, st))
    if GUI:
        ok, texts, images = c.tool('get_screenshot_of_window_as_image', {})
        p = os.path.join(OUT, 'e2e_window.png')
        if images:
            with open(p, 'wb') as f:
                f.write(images[0])
        check('the server\'s screenshot tool gives the Mixxer window as a picture', ok and images and
              len(images[0]) > 20000, (ok, texts, [len(i) for i in images]))
        ok, before = kit(c, 'mk.material(0)["knobs"]["MX Glow"]')
        ok2, r = kit(c, 'mk.set_material(0, "MX Glow", %r)' % (float(before) + 2.0,))
        ok3, ans = c.code('import bpy, mixxer_kit as mk\nwith bpy.context.temp_override(**mk._override()):\n'
                          '    bpy.ops.ed.undo()\nresult = {"glow": mk.material(0)["knobs"]["MX Glow"]}')
        after = (ans.get('result') or {}).get('glow') if isinstance(ans, dict) else None
        check('a change the kit made is one step of Undo (Cmd-Z takes it back)', ok and ok2 and ok3 and
              abs(float(r) - (float(before) + 2.0)) < 1e-4 and after is not None and
              abs(float(after) - float(before)) < 1e-4, (before, r, ans))
        ok, r = kit(c, 'mk.play()')
        time.sleep(2.0)
        ok2, st = kit(c, 'mk.status()')
        f1 = (st or {}).get('frame', {}).get('now')
        ok3, r3 = kit(c, 'mk.stop()')
        check('play and stop: the song runs in the view', ok and ok2 and ok3 and st.get('playing') and
              f1 is not None and f1 != drop, (r, f1, r3))
    RES['seconds'] = round(time.time() - t0, 1)
    if QUIT:
        try:
            c.code('import bpy\nbpy.app.timers.register(lambda: bpy.ops.wm.quit_blender() and None, '
                   'first_interval=0.5)\nresult = {"quitting": True}', timeout=20)
        except Exception as e:
            log('quit:', e)
except Exception as e:
    import traceback
    traceback.print_exc()
    check('the test ran through', False, '%s: %s' % (type(e).__name__, e))
finally:
    if c is not None:
        c.close()
n = sum(1 for x in RES['checks'] if x[1])
json.dump(RES, open(os.path.join(OUT, 'mcp_e2e.json'), 'w'), indent=1, default=str)
log('DONE %d/%d' % (n, len(RES['checks'])))
sys.exit(0 if n == len(RES['checks']) else 1)
