"""Put tuned channels of a cached song back to Mixxer's own detection (what Studio > Hit Detection > reset does).

Blender -b --factory-startup --python tool_reset_overrides.py -- <src> <song folder>
"""
import json
import os
import sys

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, D = argv[0], argv[1]
sys.path.insert(0, SRC)
from mixxer.engine import analyze, channels  # noqa: E402

info = json.load(open(os.path.join(D, 'analysis.json')))
ov = info.get('channel_overrides') or {}
print('MXRESET overrides before', sorted(ov), {k: info['channels'].get(k, {}).get('hits') for k in ov})
roles = [s['role'] for s in info['sources']]
specs = [sp for sp in channels.default_specs(roles) if sp['name'] in ov]
if specs:
    names = analyze.rechannel(D, specs, reset=True)
    info = json.load(open(os.path.join(D, 'analysis.json')))
    print('MXRESET reset', names, 'hits now', {k: info['channels'].get(k, {}).get('hits') for k in ov},
          'overrides after', info.get('channel_overrides'))
else:
    print('MXRESET nothing to reset')
