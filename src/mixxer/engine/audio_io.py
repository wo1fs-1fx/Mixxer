"""Audio file I/O for the Mixxer engine (pure numpy + macOS afconvert / ffmpeg fallback).

load(path) -> (float32 array [n_samples, n_channels], sample_rate)
write_wav(path, data, sr, bits=16)

WAV (PCM 8/16/24/32, float 32/64, WAVE_FORMAT_EXTENSIBLE) and AIFF/AIFC (big-endian, 'sowt', fl32/fl64) are parsed
directly. Everything else (mp3, m4a/aac/alac, flac, caf, ...) is converted with macOS `afconvert`, or `ffmpeg` when
present (Linux tests). Inside Blender the add-on converts what neither can read (ogg/opus) with Blender's own `aud`.
"""
import os
import shutil
import struct
import subprocess
import tempfile

import numpy as np

AUDIO_EXTS = ('.wav', '.wave', '.aif', '.aiff', '.aifc', '.mp3', '.m4a', '.aac', '.alac', '.flac', '.ogg', '.oga',
              '.opus', '.caf', '.mp4', '.m4b', '.wma', '.webm', '.mka')
NATIVE_EXTS = ('.wav', '.wave', '.aif', '.aiff', '.aifc')


class DecodeError(Exception):
    pass


# --------------------------------------------------------------------------------------------- WAV
def _pcm_to_float(raw, bits, fmt):
    if fmt == 3:  # IEEE float
        dt = {32: '<f4', 64: '<f8'}.get(bits)
        if dt is None:
            raise DecodeError('unsupported float width %d' % bits)
        return np.frombuffer(raw, dtype=dt).astype(np.float32)
    if bits == 8:
        return (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    if bits == 16:
        return np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    if bits == 24:
        b = np.frombuffer(raw, dtype=np.uint8)
        b = b[:len(b) - len(b) % 3].reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        return v.astype(np.float32) / float(1 << 23)
    if bits == 32:
        return (np.frombuffer(raw, dtype='<i4').astype(np.float64) / 2147483648.0).astype(np.float32)
    raise DecodeError('unsupported PCM width %d' % bits)


def read_wav(path):
    with open(path, 'rb') as f:
        head = f.read(12)
        if len(head) < 12 or head[8:12] != b'WAVE' or head[:4] not in (b'RIFF', b'RF64'):
            raise DecodeError('not a RIFF/WAVE file')
        rf64 = head[:4] == b'RF64'
        fmt = ch = sr = bits = None
        data_size64 = None
        while True:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            cid, size = hdr[:4], struct.unpack('<I', hdr[4:])[0]
            if cid == b'ds64':
                body = f.read(size)
                data_size64 = struct.unpack('<Q', body[8:16])[0]
                if size % 2:
                    f.read(1)
                continue
            if cid == b'fmt ':
                body = f.read(size)
                fmt, ch, sr = struct.unpack('<HHI', body[:8])
                bits = struct.unpack('<H', body[14:16])[0]
                if fmt == 0xFFFE and len(body) >= 26:
                    fmt = struct.unpack('<H', body[24:26])[0]
                if size % 2:
                    f.read(1)
                continue
            if cid == b'data':
                if fmt is None:
                    raise DecodeError('data chunk before fmt chunk')
                if fmt not in (1, 3):
                    raise DecodeError('compressed WAV (format %d)' % fmt)
                if rf64 and size == 0xFFFFFFFF and data_size64:
                    size = data_size64
                raw = f.read(size)
                block = ch * (bits // 8)
                raw = raw[:len(raw) - len(raw) % block]
                x = _pcm_to_float(raw, bits, fmt).reshape(-1, ch)
                return x, int(sr)
            f.seek(size + (size % 2), 1)
    raise DecodeError('no data chunk')


# --------------------------------------------------------------------------------------------- AIFF
def _ext80(b):
    """80-bit IEEE 754 extended -> float (the AIFF sample rate)."""
    exp = ((b[0] & 0x7F) << 8) | b[1]
    mant = struct.unpack('>Q', b[2:10])[0]
    if exp == 0 and mant == 0:
        return 0.0
    sign = -1.0 if b[0] & 0x80 else 1.0
    return sign * mant * 2.0 ** (exp - 16383 - 63)


def read_aiff(path):
    with open(path, 'rb') as f:
        head = f.read(12)
        if head[:4] != b'FORM' or head[8:12] not in (b'AIFF', b'AIFC'):
            raise DecodeError('not an AIFF file')
        aifc = head[8:12] == b'AIFC'
        ch = frames = bits = sr = None
        comp = b'NONE'
        while True:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            cid, size = hdr[:4], struct.unpack('>I', hdr[4:])[0]
            if cid == b'COMM':
                body = f.read(size)
                ch, frames, bits = struct.unpack('>hIh', body[:8])
                sr = _ext80(body[8:18])
                if aifc and len(body) >= 22:
                    comp = body[18:22]
                if size % 2:
                    f.read(1)
                continue
            if cid == b'SSND':
                if ch is None:
                    raise DecodeError('SSND before COMM')
                offset = struct.unpack('>I', f.read(4))[0]
                f.read(4)
                f.read(offset)
                raw = f.read(size - 8 - offset)
                c = comp.lower()
                if c in (b'fl32',):
                    x = np.frombuffer(raw[:len(raw) - len(raw) % 4], dtype='>f4').astype(np.float32)
                elif c in (b'fl64',):
                    x = np.frombuffer(raw[:len(raw) - len(raw) % 8], dtype='>f8').astype(np.float32)
                elif c in (b'none', b'twos', b'sowt'):
                    width = (bits + 7) // 8
                    raw = raw[:len(raw) - len(raw) % width]
                    if c == b'sowt':
                        x = _pcm_to_float(raw, width * 8, 1)
                    else:
                        if width == 1:
                            x = np.frombuffer(raw, dtype=np.int8).astype(np.float32) / 128.0
                        elif width == 2:
                            x = np.frombuffer(raw, dtype='>i2').astype(np.float32) / 32768.0
                        elif width == 3:
                            b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
                            v = (b[:, 0] << 16) | (b[:, 1] << 8) | b[:, 2]
                            v = np.where(v >= 1 << 23, v - (1 << 24), v)
                            x = v.astype(np.float32) / float(1 << 23)
                        elif width == 4:
                            x = (np.frombuffer(raw, dtype='>i4').astype(np.float64) / 2147483648.0).astype(np.float32)
                        else:
                            raise DecodeError('unsupported AIFF width %d' % bits)
                else:
                    raise DecodeError('compressed AIFC (%r)' % comp)
                x = x[:len(x) - len(x) % ch].reshape(-1, ch)
                return x, int(round(sr))
            f.seek(size + (size % 2), 1)
    raise DecodeError('no SSND chunk')


# --------------------------------------------------------------------------------------------- converters
def _which(name):
    p = shutil.which(name)
    if p:
        return p
    for d in ('/usr/bin', '/opt/homebrew/bin', '/usr/local/bin'):
        q = os.path.join(d, name)
        if os.path.exists(q):
            return q
    return None


def convert_to_wav(path, out_path):
    """Decode anything macOS (afconvert) or ffmpeg can read into a 32-bit float WAV. Returns out_path."""
    errs = []
    af = _which('afconvert')
    if af:
        r = subprocess.run([af, '-f', 'WAVE', '-d', 'LEF32', path, out_path], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 44:
            return out_path
        errs.append('afconvert: ' + (r.stderr or r.stdout).strip()[:200])
    ff = _which('ffmpeg')
    if ff:
        r = subprocess.run([ff, '-v', 'error', '-y', '-i', path, '-c:a', 'pcm_f32le', out_path],
                           capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(out_path):
            return out_path
        errs.append('ffmpeg: ' + r.stderr.strip()[:200])
    raise DecodeError('cannot decode %s (%s)' % (os.path.basename(path), '; '.join(errs) or 'no decoder found'))


def load(path, tmpdir=None):
    """Read an audio file -> (float32 [n, ch], sr)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.wav', '.wave'):
        try:
            return read_wav(path)
        except DecodeError:
            pass
    elif ext in ('.aif', '.aiff', '.aifc'):
        try:
            return read_aiff(path)
        except DecodeError:
            pass
    td = tmpdir or tempfile.mkdtemp(prefix='mixxer_dec_')
    os.makedirs(td, exist_ok=True)          # (afconvert can't create its output in a folder that isn't there)
    out = os.path.join(td, os.path.splitext(os.path.basename(path))[0] + '.dec.wav')
    convert_to_wav(path, out)
    try:
        return read_wav(out)
    finally:
        if tmpdir is None:
            shutil.rmtree(td, ignore_errors=True)


def write_wav(path, data, sr, bits=16):
    """Write [n] or [n, ch] float audio. bits 16/24 PCM or 32 (float)."""
    x = np.asarray(data, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    n, ch = x.shape
    if bits == 32:
        fmt, payload = 3, x.astype('<f4').tobytes()
    elif bits == 24:
        v = np.clip(np.round(x * 8388607.0), -8388608, 8388607).astype('<i4').reshape(-1)
        b = v.view(np.uint8).reshape(-1, 4)[:, :3]
        fmt, payload = 1, b.tobytes()
    else:
        bits = 16
        fmt, payload = 1, np.clip(np.round(x * 32767.0), -32768, 32767).astype('<i2').tobytes()
    block = ch * bits // 8
    tmp = path + '.part'
    with open(tmp, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', 36 + len(payload)) + b'WAVE')
        f.write(b'fmt ' + struct.pack('<IHHIIHH', 16, fmt, ch, sr, sr * block, block, bits))
        f.write(b'data' + struct.pack('<I', len(payload)))
        f.write(payload)
    os.replace(tmp, path)
    return path


# --------------------------------------------------------------------------------------------- helpers
def to_mono(x):
    x = np.asarray(x, dtype=np.float32)
    return x if x.ndim == 1 else x.mean(axis=1)


def duration(x, sr):
    return len(x) / float(sr)
