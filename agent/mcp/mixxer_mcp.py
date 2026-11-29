"""Let an agent (Claude) into Mixxer: wake Blender's MCP add-on inside this Mixxer session.

    MCP client <- MCP / stdio -> blender-mcp <- TCP socket, port 9877 -> the MCP add-on inside Mixxer

Run it as Mixxer starts (the launcher 'Open Mixxer for Claude.command' does exactly this):

    "<...>/Mixxer.app/Contents/MacOS/Mixxer" --online-mode --python "<...>/agent/mcp/mixxer_mcp.py"

or for a Mixxer with no window, serving until it is stopped (Ctrl-C):

    "<...>/Mixxer.app/Contents/MacOS/Mixxer" --app-template Mixxer -b --online-mode \
        --python "<...>/agent/mcp/mixxer_mcp.py" --command blender_mcp --port 9877

What it does, in that session only:
  - the first time on a Mac, puts the add-on (the blender_mcp_addon-*.zip next to this file: Blender Lab's 'MCP',
    GPL-3.0-or-later, https://www.blender.org/lab/mcp-server/) into Mixxer's own extensions folder;
  - switches it on, sets its port (9877: Blender's own copy keeps 9876, so Blender and Mixxer can both be open and
    an agent always knows which of the two it is talking to) and starts its server;
  - writes ~/Library/Application Support/Mixxer/mcp_session.json (port, pid, when) while the server is up.

Nothing is kept for the next time Mixxer opens: Mixxer started the usual way (the Dock, a double-click) never loads
the add-on and has no port open. That is by Blender's design for app templates (an add-on switched on in Mixxer's
preferences is not remembered) and it is what you want here: the add-on runs any Python it is sent, so it is only
there in a session you opened for an agent. It also refuses to start without online access, which is what
--online-mode gives it for this session.

The port: 9877, or $MIXXER_MCP_PORT, or `-- --port N` at the end of the first command (for the one with no
window give the same number to `--command blender_mcp --port N`: what follows --command is Blender's).
Other uses (Mixxer closed, a background run: `Mixxer -b --python mixxer_mcp.py -- --status`):
    --status    how things stand: is the add-on in Mixxer's extensions, which version, is a session up
    --install   only put the add-on into Mixxer's extensions (what the first start does by itself)
    --remove    take it out again

It works only in Mixxer's own settings folder (~/Library/Application Support/Mixxer/blender) and refuses anywhere
else: your own Blender and its preferences are never touched. Every line it prints starts MIXXER_MCP."""
import argparse
import atexit
import glob
import json
import os
import shutil
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = 'mcp'
MOD = 'bl_ext.user_default.' + PKG


def say(*a):
    print('MIXXER_MCP', *a, flush=True)


def ext_dir():
    return os.path.join(bpy.utils.user_resource('EXTENSIONS'), 'user_default', PKG)


def session_file():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.normpath(bpy.utils.user_resource('CONFIG')))),
                        'mcp_session.json')


def own_settings():
    cfg = bpy.utils.user_resource('CONFIG')
    env = os.environ.get('BLENDER_USER_CONFIG', '')
    return bool('Mixxer' in cfg and os.path.isdir(cfg) and env and os.path.normpath(env) == os.path.normpath(cfg))


def installed_version():
    try:
        for ln in open(os.path.join(ext_dir(), 'blender_manifest.toml'), encoding='utf-8'):
            if ln.startswith('version'):
                return ln.split('=', 1)[1].strip().strip('"')
    except OSError:
        pass
    return None


def install(zp=None):
    """The add-on's files into Mixxer's extensions folder (Blender's own installer; unpacked by hand if that
    fails). -> the version that is there."""
    zips = [zp] if zp else sorted(glob.glob(os.path.join(HERE, 'blender_mcp_addon-*.zip')))
    if not zips or not os.path.isfile(zips[-1]):
        raise RuntimeError('no blender_mcp_addon-*.zip next to this file (%s)' % HERE)
    say('putting', os.path.basename(zips[-1]), 'into', ext_dir())
    err = None
    try:
        bpy.ops.extensions.package_install_files(filepath=zips[-1], repo='user_default', enable_on_install=False,
                                                 overwrite=True)
    except Exception as e:
        err = repr(e)
    if installed_version() is None:
        import zipfile
        say('the installer did not put it in (%s): unpacking it by hand' % (err or 'no error given'))
        os.makedirs(ext_dir(), exist_ok=True)
        with zipfile.ZipFile(zips[-1]) as z:
            z.extractall(ext_dir())
    if installed_version() is None:
        raise RuntimeError('could not put the add-on into %s' % ext_dir())
    return installed_version()


def state():
    out = {'installed': installed_version() is not None, 'version': installed_version(), 'folder': ext_dir(),
           'settings': bpy.utils.user_resource('CONFIG'), 'session': None}
    try:
        s = json.load(open(session_file(), encoding='utf-8'))
        try:
            os.kill(int(s.get('pid', 0)), 0)
            out['session'] = s
        except (OSError, ValueError):
            out['session_file_left_behind'] = s
    except (OSError, ValueError):
        pass
    return out


def wake(host, port):
    """Switch the add-on on for this session and, in a Mixxer with a window, start its server."""
    import addon_utils
    if not bpy.app.online_access:
        raise RuntimeError('online access is off: start Mixxer with --online-mode (the add-on refuses without it)')
    if installed_version() is None:
        install()
        try:
            bpy.ops.extensions.repo_refresh_all()
        except Exception:
            pass
    prefs = bpy.context.preferences
    if prefs.addons.get(MOD) is None:
        addon_utils.enable(MOD, default_set=True, persistent=True)
    ad = prefs.addons.get(MOD)
    mod = sys.modules.get(MOD)
    if ad is None or ad.preferences is None or mod is None:
        raise RuntimeError('the add-on is in %s but would not switch on' % ext_dir())
    ad.preferences.host = host
    ad.preferences.port = int(port)
    if bpy.app.background:
        say('ready: no window, so the server is started by `--command blender_mcp --port %d` after this' % port)
        return
    srv = mod.mcp_to_blender_server
    # the add-on's own auto start would come a second later: do it now, and say how it went
    if bpy.app.timers.is_registered(mod._autostart_timer):
        bpy.app.timers.unregister(mod._autostart_timer)

    def start():
        try:
            if not srv.is_running():
                r = bpy.ops.blmcp.server_start()
                if 'FINISHED' not in r:
                    raise RuntimeError('the server would not start (is port %d taken? `lsof -nP -iTCP:%d`)'
                                       % (port, port))
            info = {'port': int(port), 'host': host, 'pid': os.getpid(), 'app': bpy.app.binary_path,
                    'addon': installed_version(), 'since': time.strftime('%Y-%m-%d %H:%M:%S')}
            with open(session_file(), 'w', encoding='utf-8') as f:
                json.dump(info, f)
            atexit.register(lambda: os.path.exists(session_file()) and os.remove(session_file()))
            say('OK listening', json.dumps(info))
        except Exception as e:
            say('FAILED:', e)
        return None
    bpy.app.timers.register(start, first_interval=0.3, persistent=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser(prog='mixxer_mcp.py')
    ap.add_argument('--port', type=int, default=int(os.environ.get('MIXXER_MCP_PORT', '9877')))
    ap.add_argument('--host', default='localhost')
    ap.add_argument('--status', action='store_true')
    ap.add_argument('--install', action='store_true')
    ap.add_argument('--remove', action='store_true')
    a, _rest = ap.parse_known_args(argv)        # (a `--command blender_mcp --port N` after it is Blender's)
    if not own_settings():
        say('FAILED: this is not Mixxer\'s own settings folder (%r). Run it with Mixxer.app/Contents/MacOS/Mixxer, '
            'not with Blender.' % bpy.utils.user_resource('CONFIG'))
        return 1
    if not 1024 <= a.port <= 65535:
        say('FAILED: a port is 1024 to 65535')
        return 1
    if a.status:
        say('OK', json.dumps(state()))
        return 0
    if a.remove:
        if os.path.isdir(ext_dir()):
            shutil.rmtree(ext_dir())            # (only the folder this script put there)
        say('removed')
        say('OK', json.dumps(state()))
        return 0
    if a.install:
        install()
        say('OK', json.dumps(state()))
        return 0
    wake(a.host, a.port)
    return None


try:
    code = main()
except Exception as e:
    import traceback
    traceback.print_exc()
    say('FAILED:', e)
    code = 1
if code is not None and bpy.app.background and '--command' not in sys.argv:
    sys.exit(code)              # (a background run that only asked something: Mixxer with a window stays open)
