"""Download a model's weights into Mixxer's runtime, on demand, with progress.

    <blender python3.13> -s -E download.py --model MODEL_ID --runtime DIR --status FILE

Each file goes to <runtime>/models/<model id>/<name>.part first (a stopped download resumes there with an HTTP Range
request), is checked against its size and SHA-256, then renamed into place, so a half-written file is never used.
The status file is the installer's ({stage, progress, message, done, error}) for the add-on's job poller. Blender's
Python verifies HTTPS against its bundled certifi certificates. Nothing outside <runtime>/models is written.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

CHUNK = 1 << 20


def _status(path, stage, progress, message, done=False, error=None, result=None):
    if not path:
        print(stage, round(progress, 3), message, flush=True)
        return
    tmp = path + '.part'
    with open(tmp, 'w') as f:
        json.dump({'stage': stage, 'progress': progress, 'message': message, 'done': done, 'error': error,
                   'result': result, 'time': time.time()}, f)
    os.replace(tmp, path)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(CHUNK * 8), b''):
            h.update(block)
    return h.hexdigest()


def fetch(url, dest, size=None, sha256=None, progress=None, timeout=60):
    """url -> dest. progress(done_bytes, total_bytes). Resumes a dest + '.part' left by a stopped download. Raises
    on a size or checksum mismatch (the bad file is removed)."""
    part = dest + '.part'
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if size and have > size:
        os.remove(part)
        have = 0
    if not (size and have == size):
        req = urllib.request.Request(url, headers={'User-Agent': 'Mixxer (Blender add-on) model download'})
        if have:
            req.add_header('Range', 'bytes=%d-' % have)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if have and r.status != 206:            # the server ignored the range: start again
                have = 0
            total = size or (have + int(r.headers.get('Content-Length') or 0)) or None
            last = 0.0
            with open(part, 'ab' if have else 'wb') as f:
                while True:
                    block = r.read(CHUNK)
                    if not block:
                        break
                    f.write(block)
                    have += len(block)
                    now = time.time()
                    if progress and now - last > 0.25:
                        progress(have, total)
                        last = now
        if progress:
            progress(have, size or have)
    if size and os.path.getsize(part) != size:
        got = os.path.getsize(part)
        os.remove(part)
        raise RuntimeError('download incomplete: %d of %d bytes' % (got, size))
    if sha256:
        got = sha256_of(part)
        if got.lower() != sha256.lower():
            os.remove(part)
            raise RuntimeError('checksum mismatch (%s...): the download was removed' % got[:12])
    os.replace(part, dest)
    return dest


def download_model(runtime, model_id, progress=None):
    """Every file of the model that isn't on this Mac yet -> <runtime>/models/<model id>/. progress(fraction,
    message)."""
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.dirname(os.path.dirname(here))
    if src not in sys.path:
        sys.path.insert(0, src)
    from mixxer.sep import models
    m = models.info(model_id)
    if m is None or m['family'] == 'demucs':
        raise ValueError('nothing to download for %r' % model_id)
    files = m.get('files', [])
    total = sum(int(f.get('size') or 0) for f in files) or 1
    done_before = 0
    d = models.model_dir(runtime, model_id)
    for f in files:
        dest = os.path.join(d, f['name'])
        if os.path.exists(dest) and (not f.get('size') or os.path.getsize(dest) == f['size']):
            done_before += int(f.get('size') or 0)
            continue
        t0 = time.time()

        def prog(have, tot, base=done_before, t0=t0):
            if not progress:
                return
            rate = have / max(0.5, time.time() - t0)
            left = (total - base - have) / rate if rate > 0 else None
            progress(min(0.99, (base + have) / float(total)),
                     'Downloading %s: %d of %d MB%s' % (m['short'], (base + have) // 1000000, total // 1000000,
                                                        ', about %d s left' % left if left else ''))
        fetch(f['url'], dest, size=f.get('size'), sha256=f.get('sha256'), progress=prog)
        if not f.get('sha256'):
            # no published checksum: keep this download's, so a later copy can be compared with it
            with open(dest + '.sha256', 'w') as fh:
                fh.write(sha256_of(dest))
        done_before += int(f.get('size') or os.path.getsize(dest))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--runtime', required=True)
    ap.add_argument('--status', default=None)
    a = ap.parse_args()
    try:
        _status(a.status, 'download', 0.0, 'Starting the download')
        d = download_model(a.runtime, a.model, lambda f, msg: _status(a.status, 'download', f, msg))
        _status(a.status, 'done', 1.0, 'Downloaded', done=True, result={'model': a.model, 'dir': d})
        return 0
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(tb, flush=True)
        _status(a.status, 'error', 0.0, 'Download failed: %s' % str(e).splitlines()[0][:160] if str(e) else repr(e),
                done=True, error=tb)
        return 1


if __name__ == '__main__':
    sys.exit(main())
