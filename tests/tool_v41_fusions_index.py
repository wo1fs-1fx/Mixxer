"""Tool (not a test), v41: Mixxer's index of the FX Playlist Fusions (assets/fxp/fxp_fusions.json), made from the
package FX_Playlist_Presets_Fusions_1.21_for_Mixxer.zip: its blends/manifest.json (the exporter's index, with the
all-in-one file's scene, collection, drive and camera names under 'library') and wiring.json (what each file reads,
what rendering it with its values held still showed).

python3 -I tool_v41_fusions_index.py <package folder> <out json>

The same fields as fxp_presets.json (the first package's), and 'based_on' (the first-list preset whose motion and loop
it keeps) and 'drawn' ('material': one card and a material, or 'geometry'). Reads JSON only: nothing of the package
is run."""
import json
import os
import sys

PKG, OUT = sys.argv[1], sys.argv[2]
FIRST = os.path.join(os.path.dirname(os.path.abspath(OUT)), 'fxp_presets.json')     # (the first package's index)
first = {e['key'] for e in json.load(open(FIRST))['presets']} if os.path.exists(FIRST) else set()
man = json.load(open(os.path.join(PKG, 'blends', 'manifest.json')))
wir = json.load(open(os.path.join(PKG, 'wiring.json')))['presets']
lib = man['library']


def _base(b):
    """based_on, its key as the first index has it (Seams' says 'plexus' for rx_plexus)."""
    if b and b.get('key') not in first and 'rx_' + str(b.get('key')) in first:
        b = dict(b, key='rx_' + b['key'])
    return b


in_lib = {s['key']: s for s in lib['scenes']}
out = []
for p in man['presets']:
    k = p['key']
    w = wir[k]
    s = in_lib[k]
    ch = w.get('checks') or {}
    out.append({
        'key': k, 'name': p['name'], 'scene': s['scene'], 'collection': s['collection'],
        'drive_object': s['drive_object'], 'camera': s['camera'], 'desc': p['description'],
        'sources': p.get('sources', []), 'new_in': p.get('new_in'), 'palette': p.get('palette_name'),
        'reads': (w.get('drive') or {}).get('reads', []), 'lit': ch.get('lit'),
        'repeats_every': ch.get('repeats_every'), 'notes': p.get('notes', []), 'file': p.get('file'),
        'based_on': _base(p.get('based_on')), 'drawn': 'material' if w.get('drawn_in_material') else 'geometry',
        'review': w.get('review'),
    })
doc = {
    'about': 'FX Playlist Presets, the Fusions %s (Blender %s): 30 audio-reactive presets, wired as the first list\'s, '
             'as Mixxer plays them (viz/fxplaylist.py). From the package\'s manifest.json and wiring.json '
             '(tests/tool_v41_fusions_index.py).' % (man['addon_version'], man['blender']),
    'package': {'addon_version': man['addon_version'], 'blender': man['blender'], 'written': man['written'],
                'library': lib['file'], 'library_bytes': lib['bytes']},
    'presets': out,
}
with open(OUT, 'w') as f:
    json.dump(doc, f, indent=1)
print('wrote', OUT, len(out), 'presets;', sum(e['drawn'] == 'material' for e in out), 'in a material')
