#!/usr/bin/env python3
"""Check the road from an MCP client into Mixxer, and run a line of Python in it, with nothing but Python 3.

    MCP client <- MCP / stdio -> blender-mcp <- TCP socket, port 9877 -> the MCP add-on inside Mixxer

This file plays the MCP client: it starts Blender's MCP server (blender-mcp) the way Claude would, pointed at
Mixxer's port, and calls its tools. Mixxer has to be open with its MCP add-on awake ('Open Mixxer for Claude').

    python3 mcp_check.py                              is it Mixxer on the other end? (binary, build, file, song)
    python3 mcp_check.py --list                       the server's tools
    python3 mcp_check.py --code 'result = {"frame": bpy.context.scene.frame_current}'
    python3 mcp_check.py --file some_script.py        Python from a file (it assigns a dict to `result`)
    python3 mcp_check.py --tool get_objects_summary   any other tool; --args '{"name": "CAM_Mixxer"}' for its input
    python3 mcp_check.py --shot view.png              the Mixxer window as a picture (the server's screenshot tool)

    --port 9877       the port Mixxer's add-on listens on (mixxer_mcp.py sets it; Blender's own is 9876)
    --server PATH     the program to start as the MCP server. Default: mixxer-mcp-server.sh next to this file
                      (what an agent registers as its "mixxer" server), which finds blender-mcp in
                      $BLENDER_MCP_SERVER, the Claude desktop app's Blender connector, or the PATH
    --timeout 120     seconds to wait for one answer

Prints one JSON object and exits 0 when the call worked, 1 when not (the object then says why)."""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import threading
import time

WHO = r'''
import bpy, os, sys
m = sys.modules.get('mixxer')
sc = bpy.context.scene
song = None
try:
    if m is not None:
        from mixxer import bake
        s = bake.song(sc) or {}
        song = s.get('name')
except Exception as e:
    song = 'error: %r' % (e,)
result = {'binary': bpy.app.binary_path, 'blender': bpy.app.version_string, 'mixxer': m is not None,
          'mixxer_source': os.path.dirname(os.path.dirname(m.__file__)) if m is not None else None,
          'file': bpy.data.filepath, 'unsaved_changes': bpy.data.is_dirty, 'song': song,
          'preset': sc.get('mx_preset', ''), 'frame': sc.frame_current, 'background': bpy.app.background}
'''


def find_server(given=None):
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [given, os.path.join(here, 'mixxer-mcp-server.sh'), os.environ.get('BLENDER_MCP_SERVER'),
             os.path.expanduser('~/Library/Application Support/Claude/Claude Extensions/'
                                'ant.dir.gh.blender.blender-mcp/.venv/bin/blender-mcp'),
             shutil.which('blender-mcp')]
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


class Client:
    """A minimal MCP client over stdio: initialize, tools/list, tools/call."""

    def __init__(self, server, port=9877, host='localhost', timeout=120.0):
        env = dict(os.environ, BLENDER_MCP_PORT=str(port), BLENDER_MCP_HOST=host, MIXXER_MCP_PORT=str(port),
                   MIXXER_MCP_HOST=host)
        self.timeout = timeout
        cmd = ['/bin/sh', server] if server.endswith('.sh') else [server]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=env, text=True, bufsize=1)
        self.lines, self.err = [], []
        self.cv = threading.Condition()
        threading.Thread(target=self._read, args=(self.p.stdout, self.lines), daemon=True).start()
        threading.Thread(target=self._read, args=(self.p.stderr, self.err), daemon=True).start()
        self.n = 0
        self.info = self.call('initialize', {'protocolVersion': '2024-11-05', 'capabilities': {},
                                             'clientInfo': {'name': 'mixxer-mcp-check', 'version': '1'}})
        self.send({'jsonrpc': '2.0', 'method': 'notifications/initialized'})

    def _read(self, pipe, into):
        for ln in pipe:
            with self.cv:
                into.append(ln)
                self.cv.notify_all()
        with self.cv:
            into.append(None)
            self.cv.notify_all()

    def send(self, msg):
        self.p.stdin.write(json.dumps(msg) + '\n')
        self.p.stdin.flush()

    def call(self, method, params=None, timeout=None):
        self.n += 1
        mid = self.n
        self.send({'jsonrpc': '2.0', 'id': mid, 'method': method, 'params': params or {}})
        end = time.time() + (timeout or self.timeout)
        seen = 0
        while True:
            with self.cv:
                while seen >= len(self.lines):
                    left = end - time.time()
                    if left <= 0:
                        raise TimeoutError('no answer to %s in %.0f s' % (method, timeout or self.timeout))
                    self.cv.wait(min(left, 1.0))
                ln = self.lines[seen]
                seen += 1
            if ln is None:
                raise RuntimeError('the server stopped: %s' % ''.join(x for x in self.err if x)[-600:])
            try:
                msg = json.loads(ln)
            except ValueError:
                continue
            if msg.get('id') == mid:
                with self.cv:
                    del self.lines[:seen]
                if 'error' in msg:
                    raise RuntimeError('%s: %s' % (method, json.dumps(msg['error'])[:600]))
                return msg.get('result')

    def tools(self):
        return [t['name'] for t in self.call('tools/list').get('tools', [])]

    def tool(self, name, args=None, timeout=None):
        """-> (ok, texts, images): the tool's text parts (JSON decoded where they are JSON) and its pictures (bytes)."""
        r = self.call('tools/call', {'name': name, 'arguments': args or {}}, timeout=timeout)
        texts, images = [], []
        for c in r.get('content', []):
            if c.get('type') == 'text':
                t = c.get('text', '')
                try:
                    t = json.loads(t)
                except ValueError:
                    pass
                texts.append(t)
            elif c.get('type') == 'image':
                images.append(base64.b64decode(c.get('data', '')))
        return (not r.get('isError', False)), texts, images

    def code(self, code, timeout=None):
        """Python in Mixxer -> the tool's answer (a dict with 'result' when the code assigned one)."""
        ok, texts, _im = self.tool('execute_blender_code', {'code': code}, timeout=timeout)
        ans = texts[0] if texts else None
        if isinstance(ans, dict) and ans.get('status') == 'error':
            ok = False
        return ok, ans

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def main():
    ap = argparse.ArgumentParser(description='Check the MCP road into Mixxer.')
    ap.add_argument('--port', type=int, default=int(os.environ.get('BLENDER_MCP_PORT', '9877')))
    ap.add_argument('--host', default='localhost')
    ap.add_argument('--server', default=None)
    ap.add_argument('--timeout', type=float, default=120.0)
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--code', default=None)
    ap.add_argument('--file', default=None)
    ap.add_argument('--tool', default=None)
    ap.add_argument('--args', default='{}')
    ap.add_argument('--shot', default=None)
    a = ap.parse_args()
    server = find_server(a.server)
    if server is None:
        print(json.dumps({'ok': False, 'why': 'no blender-mcp program found: install the Blender connector in the '
                          'Claude desktop app, or `pip install git+https://projects.blender.org/lab/blender_mcp.git`, '
                          'or pass --server PATH'}))
        return 1
    out = {'ok': False, 'server': server, 'port': a.port}
    c = None
    try:
        c = Client(server, a.port, a.host, a.timeout)
        out['server_name'] = (c.info or {}).get('serverInfo', {}).get('name')
        if a.list:
            out['tools'] = c.tools()
            out['ok'] = True
        elif a.tool:
            ok, texts, images = c.tool(a.tool, json.loads(a.args))
            out.update(ok=ok, answer=texts, pictures=len(images))
        elif a.shot:
            ok, texts, images = c.tool('get_screenshot_of_window_as_image', {})
            if images:
                with open(a.shot, 'wb') as f:
                    f.write(images[0])
            out.update(ok=ok and bool(images), answer=texts, picture=a.shot if images else None)
        else:
            code = a.code or (open(a.file, encoding='utf-8').read() if a.file else WHO)
            ok, ans = c.code(code)
            out.update(ok=ok, answer=ans)
            if not a.code and not a.file and isinstance(ans, dict):
                r = ans.get('result') if isinstance(ans.get('result'), dict) else {}
                out['inside_mixxer'] = bool(r.get('mixxer'))
    except Exception as e:
        out['why'] = '%s: %s' % (type(e).__name__, e)
        if 'refused' in str(e).lower() or 'connect' in str(e).lower():
            out['hint'] = 'Nothing is listening on port %d: open Mixxer with "Open Mixxer for Claude.command" ' \
                          '(Mixxer --online-mode --python agent/mcp/mixxer_mcp.py).' % a.port
    finally:
        if c is not None:
            c.close()
    print(json.dumps(out, indent=1, default=str))
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
