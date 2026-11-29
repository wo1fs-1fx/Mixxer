"""v55: write src/mixxer/adjust_quiet.py - the controls that changed nothing in each preset's picture - from the
audit's results (tests/tool_v55_audit.py: every preset put on, every control of Preset Settings turned, the picture
rendered before and after).

    python3 tool_v55_quiet.py <audit_*.json ...> --out <src/mixxer/adjust_quiet.py> [--report <quiet.json>]
                              [--sat <{preset: how colourful its test frame is}.json>]

A control is quiet in a preset when it was drawn in view (not greyed out, not one of Shape & Motion's own rows) and
every one of its tries left the picture as it was: two or three other values on a kick, a snare and a drop (test A),
then the ends of its slider on the kick frame and on four more frames through the song (test B). Preset Settings
draws those folded away, 'No effect in this preset' (adjust.quiet_ids). Never quiet: Bloom and Bloom From (the one
is nothing until the other comes down), Hue and Saturation, and a control drawn greyed out - it waits on another
(the Tunnel's corner radius on Corners, adjust.GATES), which is not the same as showing nothing. (An audit made
before the window greyed those - one whose census has no quiet_list - gives no customizer setting to the list.)

The masters have two names of their own in the list: 'M|glow' where the Glow over all changed nothing (folded like
the rest), and 'M|hue' where Hue changed nothing in both tests although the preset's test frame has colour (the
audit's frame_sat, or --sat for an audit made before it wrote that; SAT_MIN) - Preset Settings then turns the whole
picture (adjust.collect). A picture without colour (4D Julia's black and white) is left to its swatches.
Plain Python, no Blender."""
import collections
import json
import os
import sys

NEVER = ('S|bloom', 'S|bloom_from')
SAT_MIN = 0.08          # (how colourful a frame is, 0-1: 4D Julia 0.00, the memory smears 0.35-0.56, Video Synth 0.61)


def load(paths):
    """The audits' items; a preset audited in several of them has the later one's answers over the earlier's."""
    items = {}
    for p in paths:
        with open(p) as fh:
            for k, it in json.load(fh).get('items', {}).items():
                items.setdefault(k, {}).update(it)
    return items


def master(rows, label):
    """The master of this name among a preset's rows (drawn in Colour, with no name of its own), or None."""
    for r in rows:
        if r['label'] == label and r['section'].split(' / ')[0] == 'Colour' and (
                not r.get('id') or str(r.get('id')).startswith('M|')):
            return r
    return None


def dead(r):
    return r is not None and not r.get('grey') and r.get('live') is False and r.get('live_b') is False


def quiet_of(item, sat=None):
    """(the preset's visualizers' names, the ids of its quiet controls) from its audit, or None when it was not
    tested (a simulation). sat: how colourful its test frame is, when the audit did not write it."""
    rows = item.get('knobs')
    if rows is None:
        return None
    by = collections.defaultdict(list)
    for r in rows:
        if r.get('id') and not r['section'].startswith('Shape & Motion'):
            by[r['id']].append(r)
    quiet = []
    greys_known = 'quiet_list' in (item.get('census') or {})
    for rid, rs in by.items():
        if rid in NEVER or (rid.startswith('H|') and not greys_known):
            continue
        if rid.startswith('M|'):                # (the masters: below)
            continue
        if all(dead(r) for r in rs):
            quiet.append(rid)
    if not item.get('fxp'):
        cen = item.get('census') or {}
        if dead(master(rows, 'Glow')):
            quiet.append('M|glow')
        # (Hue with nothing to turn in a picture that has colour; or the list this audit ran with said so already -
        # Hue then turned the whole picture, and is alive for that)
        sat = item.get('frame_sat', sat)
        if sat is not None and sat >= SAT_MIN and ('M|hue' in (cen.get('quiet_list') or []) or (
                dead(master(rows, 'Hue')) and not cen.get('picture'))):
            quiet.append('M|hue')
    lay = [x['name'] for x in (item.get('census') or {}).get('layers', [])]
    return lay, sorted(quiet)


def write(table, path, source):
    out = ['"""v55: the controls that changed nothing in each preset\'s picture when it was tested as it is built - '
           'Preset',
           'Settings draws them folded away (\'No effect in this preset\'), see adjust.quiet_ids. Written by',
           'tests/tool_v55_quiet.py from the audit\'s renders (tests/tool_v55_audit.py); not by hand.',
           '',
           '%s' % source,
           '',
           'QUIET = {preset key: ((its visualizers\' names), frozenset(control ids))}"""',
           'QUIET = {']
    for k in sorted(table):
        lay, ids = table[k]
        if not ids:
            continue
        out.append('    %r: (%r, frozenset((' % (k, tuple(lay)))
        line = '       '
        for i in ids:
            piece = ' %r,' % i
            if len(line) + len(piece) > 118:
                out.append(line)
                line = '       '
            line += piece
        out.append(line)
        out.append('    ))),')
    out.append('}')
    with open(path, 'w') as fh:
        fh.write('\n'.join(out) + '\n')


if __name__ == '__main__':
    args = sys.argv[1:]
    outp = args[args.index('--out') + 1] if '--out' in args else None
    rep = args[args.index('--report') + 1] if '--report' in args else None
    sats = json.load(open(args[args.index('--sat') + 1])) if '--sat' in args else {}
    skip = set()
    for flag in ('--out', '--report', '--sat'):
        if flag in args:
            skip.update((args.index(flag), args.index(flag) + 1))
    paths = [a for i, a in enumerate(args) if i not in skip]
    items = load(paths)
    table, n_view, n_quiet, kinds, kinds_m = {}, 0, 0, collections.Counter(), collections.Counter()
    for k, it in items.items():
        q = quiet_of(it, sats.get(k))
        if q is None:
            continue
        table[k] = q
        n_quiet += sum(1 for i in q[1] if not i.startswith('M|'))
        n_view += sum(1 for r in it['knobs'] if r.get('id') and not r.get('grey') and
                      not r['section'].startswith('Shape & Motion'))
        for i in q[1]:
            kinds[i.split('|')[0]] += 1
            if i.startswith('M|'):
                kinds_m[i] += 1
    with_q = sum(1 for v in table.values() if any(not i.startswith('M|') for i in v[1]))
    src = ('From %d presets audited on %s: %d of %d controls in view quiet, in %d presets; the Glow over all quiet '
           'in %d,\nthe whole picture turned in %d.' % (
               len(table), ', '.join(sorted(set(os.path.basename(os.path.dirname(os.path.abspath(p))) for p in paths))),
               n_quiet, n_view, with_q, kinds_m['M|glow'], kinds_m['M|hue']))
    print(src)
    print('by section:', dict(kinds))
    if outp:
        write(table, outp, src)
        print('wrote', outp)
    if rep:
        with open(rep, 'w') as fh:
            json.dump({k: {'layers': v[0], 'quiet': v[1]} for k, v in table.items()}, fh, indent=1)
