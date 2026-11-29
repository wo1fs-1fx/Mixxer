"""Bass Notes' job: the notes the bass stem plays, found two ways, kept with the song.

    <python3.13 with numpy> -s -E notesjob.py job_notes.json

job: {"song_dir", "status", "runtime", "use_model": true (Basic Pitch when it's installed), "providers": the ONNX
      Runtime providers (default the CPU)}

The bass stem is the song's BASS source in analysis.json; Mixxer's bass hits (its bass_hit channel) are the own
tracker's note starts. Both ways run (engine/bassnotes.py):
  basic_pitch   Spotify's Basic Pitch (ICASSP 2022 model, nmp.onnx) with ONNX Runtime from the runtime's site_pitch
                folder: no TensorFlow. Skipped, with the reason, when it isn't installed or fails.
  own           Mixxer's own tracker (numpy only): always, so switching Basic Pitch off always has a result.
Writes notes.json in the song's folder: each way's notes [start s, end s, MIDI note, amplitude], their summary and
how long they took, and the stem's fingerprint. The song's switch in that file (on, use) is kept as it was, so the
same song dropped again comes back the way you left it. Nothing else in the folder is written (analysis.json and
arrays.npz never are).
"""
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import numpy as np  # noqa: E402,F401

from mixxer.engine import audio_io, bassnotes as BN  # noqa: E402
from mixxer.sep import extras  # noqa: E402

NOTES_JSON = 'notes.json'


class Status:
    """The job's status file ({stage, progress, message, done, error, result}) for the add-on's poller."""
    def __init__(self, path):
        self.path = path
        self.t0 = time.time()

    def set(self, stage, progress, message, done=False, error=None, result=None):
        d = {'stage': stage, 'progress': round(float(progress), 4), 'message': message, 'done': done,
             'error': error, 'result': result, 'elapsed': round(time.time() - self.t0, 1), 'pid': os.getpid()}
        tmp = self.path + '.part'
        with open(tmp, 'w') as f:
            json.dump(d, f)
        os.replace(tmp, self.path)
        print('[%5.1fs] %-6s %3d%%  %s' % (d['elapsed'], stage, int(100 * progress), message), flush=True)


def bass_stem(info):
    """The song's bass stem (its path), or None (a song that came as a mix and wasn't split)."""
    for s in info.get('sources') or []:
        if s.get('role') == 'BASS' and s.get('path') and os.path.exists(s['path']):
            return s['path']
    return None


def fingerprint(p):
    """Which bass stem the notes are of: its folder and name, size and time (a new split or stem set changes it)."""
    s = os.stat(p)
    return '%s/%s:%d:%d' % (os.path.basename(os.path.dirname(p)), os.path.basename(p), s.st_size, int(s.st_mtime))


def rows(notes):
    return [[round(float(a), 4), round(float(b), 4), int(m), round(float(v), 4)] for a, b, m, v in notes]


def _load(p):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save(d, res):
    """Write notes.json keeping the switch it had (read again right before writing: the panel may have changed it
    while the job ran)."""
    p = os.path.join(d, NOTES_JSON)
    old = _load(p) or {}
    for k in ('on', 'use'):
        if k in old:
            res[k] = old[k]
    res.setdefault('on', True)
    if res.get('use') not in ('basic_pitch', 'own') or res['use'] not in res['sources']:
        res['use'] = 'own'                  # Basic Pitch is the default only once you've compared them by ear
    tmp = p + '.part'
    with open(tmp, 'w') as f:
        json.dump(res, f, indent=0)
    os.replace(tmp, p)
    return p


def main(jp):
    job = json.load(open(jp))
    st = Status(job['status'])
    d = job['song_dir']
    try:
        rt = job.get('runtime') or ''
        site = extras.site_dir(rt, 'basic_pitch') if rt else ''
        if site and os.path.isdir(site):
            sys.path.insert(0, site)            # onnxruntime (and the model file) live only there
        info = json.load(open(os.path.join(d, 'analysis.json')))
        stem = bass_stem(info)
        if not stem:
            raise RuntimeError('this song has no bass stem (it came as one mix): split it into stems first')
        dur = float(info.get('duration') or 0.0)
        st.set('notes', 0.05, 'Reading the bass stem')
        x, sr = audio_io.load(stem, tmpdir=os.path.join(d, '_tmp'))
        x = audio_io.to_mono(x)
        if not dur:
            dur = len(x) / float(sr)
        hits = ((info.get('channels') or {}).get('bass_hit') or {}).get('hit_times') or None
        res = {'version': BN.VERSION, 'stem': fingerprint(stem), 'stem_name': os.path.basename(stem),
               'duration': dur, 'measured': time.strftime('%Y-%m-%d %H:%M'), 'sources': {}}
        st.set('notes', 0.12, 'Bass notes: Mixxer\'s own tracker')
        t0 = time.time()
        own = BN.bass_line(BN.own_notes(x, sr, hits))
        res['sources']['own'] = {'notes': rows(own), 'summary': BN.summary(own, dur),
                                 'seconds': round(time.time() - t0, 2), 'how': 'own'}
        why = ''
        model = extras.model_path(rt, 'basic_pitch') if rt else ''
        if not job.get('use_model', True):
            why = 'switched off'
        elif not model or not os.path.exists(model):
            why = 'Basic Pitch is not installed'
        elif not BN.have_runtime():
            why = 'ONNX Runtime does not load'
        else:
            st.set('notes', 0.55, 'Bass notes: Basic Pitch')
            t0 = time.time()
            try:
                bp = BN.bass_line(BN.model_notes(x, sr, model, providers=job.get('providers')))
                import onnxruntime as ort
                res['sources']['basic_pitch'] = {
                    'notes': rows(bp), 'summary': BN.summary(bp, dur), 'seconds': round(time.time() - t0, 2),
                    'how': 'basic_pitch', 'onnxruntime': ort.__version__,
                    'providers': list(job.get('providers') or ['CPUExecutionProvider'])}
            except Exception as e:
                traceback.print_exc()
                why = 'Basic Pitch failed: %s' % e
        if why:
            res['basic_pitch_skipped'] = why
        p = save(d, res)
        own_s = res['sources']['own']['summary']
        bp_s = (res['sources'].get('basic_pitch') or {}).get('summary')
        msg = ('Bass notes: Basic Pitch %d, Mixxer\'s own %d' % (bp_s['count'], own_s['count']) if bp_s else
               'Bass notes: %d (Mixxer\'s own%s)' % (own_s['count'], '; ' + why if why else ''))
        st.set('done', 1.0, msg, done=True, result={'notes': p})
    except Exception as e:
        traceback.print_exc()
        st.set('error', 0.0, 'Bass notes failed: %s' % e, done=True, error=str(e))
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1])
