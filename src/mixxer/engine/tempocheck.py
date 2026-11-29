"""Tempo Check: every song in Mixxer's song folder with its tempo as each detector hears it, so the ones that need a
look stand out. Read only: nothing is written into the songs' folders (a song's own tracker, when its analysis
didn't keep it, runs again on its stems in a temporary folder).

    <blender python> -s -E tempocheck.py job.json

job.json  {"root": "~/Music/Mixxer", "out": "<dir>", "status": "<status.json>", "rerun": true}

Per song (a folder with an analysis.json):
  hint       a tempo in its file names ('174 Wraith ...', 'drums 100bpm'), or none
  project    the tempo Mixxer uses (the median of its grid's local tempos; a tempo map's range)
  bt_mix, bt_drums
             Beat This!'s two runs (on the mix and on the drums stem) as the song's analysis kept them: their median
             tempo, the share of the song where they agree with the project's tempo (same octave / any octave)
  own        Mixxer's own tracker: as the analysis kept it (songs analysed from v17 on), else run again from the
             song's stems without the file-name hint, so it is an opinion of its own
  apart, unsure
             stretches where Beat This!'s two runs hear different tempos, and how many of them Mixxer's own tracker
             couldn't settle (the Track panel lists them)
  verdict    'agree' (every opinion agrees with the project on most of the song), 'octave' (they agree, but one
             counts half or double time), 'check' (an opinion hears another tempo for long stretches, or a stretch
             stayed unsure: worth a listen), 'yours' (you set the tempo: typed, tapped, x2 / /2, a MIDI map), 'n/a'
  why        the reasons for 'octave' and 'check', in words
Writes <out>/tempo_check.json and tempo_check.csv.
"""
import csv
import json
import math
import os
import shutil
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(os.path.dirname(HERE))
if PKG_ROOT not in sys.path:
    sys.path.insert(0, PKG_ROOT)

from mixxer.engine import beats as BEATS  # noqa: E402
from mixxer.engine import tempomap as TM  # noqa: E402

TOL = 1.04          # tempos within 4 % agree
AGREE = 0.8         # ... on this share of the song
CSV_COLS = ['song', 'verdict', 'why', 'hint', 'own', 'own_from', 'bt_mix', 'bt_drums', 'project', 'project_min',
            'project_max', 'mode', 'parts', 'used', 'confidence', 'apart', 'unsure', 'bt_mix_agree', 'bt_drums_agree',
            'own_agree', 'bt_mix_octave', 'bt_drums_octave', 'own_octave', 'folder']


def _write(path, data):
    if not path:
        return
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def song_dirs(root):
    """The song folders under root (a folder with an analysis.json), by name."""
    out = []
    try:
        names = sorted(os.listdir(root), key=str.lower)
    except OSError:
        return out
    for nm in names:
        d = os.path.join(root, nm)
        if not nm.startswith(('_', '.')) and os.path.isfile(os.path.join(d, 'analysis.json')):
            out.append(d)
    return out


def median_bpm(bt):
    """A beat sequence's tempo: the median of its local tempos, second by second (a tempo map's middle)."""
    bt = np.asarray(bt, dtype=np.float64)
    if len(bt) < 5:
        return None
    v = TM.local_tempo_at(bt, np.arange(bt[0], bt[-1], 1.0))
    v = v[np.isfinite(v)]
    return round(float(np.median(v)), 1) if len(v) else None


def agreement(ref, est, octave=False):
    """The share of the time both cover where est's local tempo is within 4 % of ref's: in the same octave, or (octave)
    in any (tempomap.tempo_agreement). None when either has too few beats."""
    ref = np.asarray(ref, dtype=np.float64)
    est = np.asarray(est, dtype=np.float64)
    if len(ref) < 5 or len(est) < 5:
        return None
    if octave:
        return round(TM.tempo_agreement(ref, est, tol=TOL), 3)
    t = np.arange(max(ref[0], est[0]), min(ref[-1], est[-1]), 1.0)
    if not len(t):
        return None
    a, b = TM.local_tempo_at(ref, t), TM.local_tempo_at(est, t)
    ok = np.isfinite(a) & np.isfinite(b)
    if not ok.any():
        return None
    return round(float(np.mean(np.abs(np.log2(b[ok] / a[ok])) < math.log2(TOL))), 3)


def name_hint(info):
    """The tempo in the song's file names (beats.bpm_hint_from_name), or None."""
    srcs = info.get('sources') or []
    names = [info.get('name') or ''] + [s.get('name') or '' for s in srcs] + \
        [os.path.basename(s.get('path') or '') for s in srcs]
    for nm in names:
        h = BEATS.bpm_hint_from_name(nm)
        if h:
            return float(h)
    return None


def own_from_stems(info, tmp):
    """Mixxer's own tracker as the analysis runs it (on the drums stem with a little of the bass, else the mix),
    without the file-name hint -> its beat times, or None when the song's files are gone."""
    from mixxer.engine import analyze as AN
    srcs = [s for s in info.get('sources') or [] if s.get('path') and os.path.exists(s['path'])]
    pick = next((s for r in ('DRUMS', 'KICK', 'MIX') for s in srcs if s.get('role') == r), None) or \
        (srcs[0] if srcs else None)
    if pick is None:
        return None
    items = [{'path': pick['path'], 'role': pick.get('role') or 'MIX'}]
    bass = next((s for s in srcs if s.get('role') == 'BASS'), None)
    if bass is not None and pick.get('role') in ('DRUMS', 'KICK'):
        items.append({'path': bass['path'], 'role': 'BASS'})
    s = AN.load_sources(items, tmpdir=tmp)
    if not s:
        return None
    drum = s[items[0]['role']]
    o = BEATS.onset_envelope(drum.mag, drum.sr, drum.n_fft)
    b = s.get('BASS')
    if b is not None and b.mag.shape[1] == drum.mag.shape[1] and b.sr == drum.sr:
        ob = BEATS.onset_envelope(b.mag, b.sr, b.n_fft)
        o = o / (o.std() + 1e-9) + 0.35 * ob / (ob.std() + 1e-9)
    return np.asarray(BEATS.track(o, drum.rate, hint=None).get('beat_times') or [], dtype=np.float64)


def _fmt(v):
    return ('%g' % v) if v else '?'


def song_row(d, rerun=True, tmp=None):
    """One song's row (see the module's notes)."""
    with open(os.path.join(d, 'analysis.json')) as f:
        info = json.load(f)
    b = info.get('beats') or {}
    proj = np.asarray(b.get('beat_times') or [], dtype=np.float64)
    nr = b.get('neural') or {}
    vote = nr.get('vote') or {}
    spans = vote.get('spans') or []
    row = {'song': info.get('name') or os.path.basename(d), 'folder': d, 'mode': b.get('mode') or '',
           'project': median_bpm(proj) or round(float(b.get('bpm') or 0.0), 1),
           'project_min': round(float(b.get('bpm_min') or 0.0), 1),
           'project_max': round(float(b.get('bpm_max') or 0.0), 1), 'parts': len(b.get('tempo_map') or []),
           'hint': name_hint(info), 'used': vote.get('used') or nr.get('source') or '',
           'confidence': vote.get('confidence') or nr.get('confidence') or '', 'apart': len(spans),
           'unsure': sum(1 for sp in spans if not sp.get('resolved')), 'unsure_spans': [
               sp for sp in spans if not sp.get('resolved')],
           'yours': bool(b.get('forced_bpm') or b.get('hint_source') == 'user' or b.get('map_source') == 'midi' or
                         float(b.get('scale') or 1.0) != 1.0),
           'notes': []}
    if b.get('mode') == 'STEADY' and b.get('bpm'):
        row['project'] = round(float(b['bpm']), 2)
    runs = info.get('beat_this') or {}
    beats = {}
    for k in ('mix', 'drums'):
        x = np.asarray((runs.get(k) or {}).get('beats') or [], dtype=np.float64)
        beats[k] = x
        row['bt_' + k] = median_bpm(x)
        row['bt_%s_agree' % k] = agreement(proj, x)
        row['bt_%s_octave' % k] = agreement(proj, x, octave=True)
    own = np.asarray((info.get('own_tracker') or {}).get('beats') or [], dtype=np.float64)
    row['own_from'] = 'analysis' if len(own) else ''
    if not len(own) and rerun:
        try:
            own = own_from_stems(info, tmp or tempfile.gettempdir())
            if own is None:
                row['notes'].append("own tracker: the song's audio files are gone")
                own = np.zeros(0)
            row['own_from'] = 'run again' if len(own) else ''
        except Exception as e:
            row['notes'].append('own tracker: %s' % ((str(e).strip().splitlines() or [repr(e)])[-1][:80]))
            own = np.zeros(0)
    row['own'] = median_bpm(own)
    row['own_agree'] = agreement(proj, own)
    row['own_octave'] = agreement(proj, own, octave=True)
    row['verdict'], row['why'] = verdict(row)
    return row


def verdict(row):
    """-> (verdict, why): see the module's notes."""
    if row.get('yours'):
        return 'yours', 'your tempo stands'
    names = (('bt_mix', 'Beat This! on the mix'), ('bt_drums', 'Beat This! on the drums'),
             ('own', "Mixxer's own tracker"))
    have = [(k, lab) for k, lab in names if row.get(k + '_agree') is not None]
    if not have:
        return 'n/a', 'no beats to compare (analysed before Beat This! was installed?)'
    why_check, why_oct = [], []
    for k, lab in have:
        same, octv = row.get(k + '_agree'), row.get(k + '_octave')
        if same >= AGREE:
            continue
        if octv is not None and octv >= AGREE:
            r = (row.get(k) or 0.0) / max(1e-6, row.get('project') or 1.0)
            why_oct.append('%s counts %s (%s)' % (lab, 'double' if r > 1 else 'half', _fmt(row.get(k))))
        else:
            why_check.append('%s hears %s BPM on %d %% of the song' % (lab, _fmt(row.get(k)),
                                                                     round(100 * (1.0 - same))))
    hint, proj = row.get('hint'), row.get('project') or 0.0
    if hint and proj:
        r = abs(math.log2(proj / hint))
        if r >= math.log2(TOL):
            if min(r % 1.0, 1.0 - r % 1.0) < math.log2(TOL):
                why_oct.append('the file name says %g' % hint)
            else:
                why_check.append('the file name says %g' % hint)
    if row.get('unsure'):
        secs = sum(float(sp['t1']) - float(sp['t0']) for sp in row.get('unsure_spans') or [])
        why_check.insert(0, "Beat This!'s runs disagree for %d s that Mixxer's own tracker couldn't settle"
                         % round(secs))
    if why_check:
        return 'check', '; '.join(why_check + why_oct)
    if why_oct:
        return 'octave', '; '.join(why_oct)
    return 'agree', ''


def write_csv(path, rows):
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS)
        for r in rows:
            w.writerow(['' if r.get(c) is None else r.get(c) for c in CSV_COLS])


ORDER = {'check': 0, 'octave': 1, 'n/a': 2, 'yours': 3, 'agree': 4}


def main(argv):
    job = json.load(open(argv[0]))
    root = os.path.expanduser(job['root'])
    out = os.path.expanduser(job['out'])
    os.makedirs(out, exist_ok=True)
    st = {'stage': 'check', 'progress': 0.0, 'message': 'Tempo Check', 'done': False, 'error': None}
    _write(job.get('status'), st)
    dirs = song_dirs(root)
    rows = []
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix='mixxer_tempocheck_')
    try:
        for i, d in enumerate(dirs):
            st.update(progress=i / max(1, len(dirs)), message='Tempo Check: %s (%d of %d)' % (
                os.path.basename(d)[:40], i + 1, len(dirs)))
            _write(job.get('status'), st)
            try:
                rows.append(song_row(d, rerun=bool(job.get('rerun', True)), tmp=tmp))
            except Exception as e:
                rows.append({'song': os.path.basename(d), 'folder': d, 'verdict': 'n/a',
                             'why': '%s: %s' % (type(e).__name__, e), 'notes': []})
            print('TEMPOCHECK', json.dumps({k: rows[-1].get(k) for k in (
                'song', 'hint', 'own', 'bt_mix', 'bt_drums', 'project', 'verdict', 'why')}), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rows.sort(key=lambda r: (ORDER.get(r.get('verdict'), 9), (r.get('song') or '').lower()))
    res = {'version': 1, 'root': root, 'when': time.strftime('%Y-%m-%d %H:%M'), 'secs': round(time.time() - t0, 1),
           'songs': rows}
    _write(os.path.join(out, 'tempo_check.json'), res)
    write_csv(os.path.join(out, 'tempo_check.csv'), rows)
    n_check = sum(1 for r in rows if r.get('verdict') == 'check')
    st.update(progress=1.0, done=True, message='Tempo Check: %d songs, %d to check' % (len(rows), n_check),
              result={'n': len(rows), 'check': n_check})
    _write(job.get('status'), st)
    print('TEMPOCHECK_DONE %d songs in %.1f s' % (len(rows), time.time() - t0), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
