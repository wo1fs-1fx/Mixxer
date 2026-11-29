"""Plain-Python test (numpy only) of stem sets: splits cached per model, a set assembled stem by stem ('the rest of
the mix' as Other), the residual level, analyses kept per settings, DrumSep's listing, model downloads (resume,
checksum), measured speeds, and the analysis rules for drum pieces (no doubled drums in a stem sum, tuning that
doesn't fit the pieces left out, DrumSep's hit gaps).

    python3 test_stemsets.py <src_dir>
"""
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
from mixxer.engine import analyze, audio_io, channels, stemsets  # noqa: E402
from mixxer.sep import download, models, separate  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


TMP = tempfile.mkdtemp(prefix='mx_stemsets_')
SONG = os.path.join(TMP, 'Song 1234abcd')
os.makedirs(SONG)
SR = 44100
n = SR * 4
t = np.arange(n) / SR
rng = np.random.default_rng(3)
parts = {'drums': 0.3 * (np.sin(2 * np.pi * 60 * t) * (np.sin(2 * np.pi * 2 * t) > 0.9)),
         'bass': 0.2 * np.sin(2 * np.pi * 55 * t), 'vocals': 0.15 * np.sin(2 * np.pi * 440 * t),
         'guitar': 0.1 * np.sign(np.sin(2 * np.pi * 196 * t)), 'piano': 0.08 * np.sin(2 * np.pi * 523 * t),
         'other': 0.05 * rng.standard_normal(n)}
stereo = {k: np.stack([v, 0.9 * v], axis=1).astype(np.float32) for k, v in parts.items()}
mix = sum(stereo.values())
read = lambda p: audio_io.load(p)  # noqa: E731


def write_set(model, names, err=None):
    d = os.path.join(stemsets.stem_dir(SONG), model)
    os.makedirs(d, exist_ok=True)
    out = []
    for k in names:
        x = stereo[k].copy()
        if k == 'other' and len(names) == 4:          # a 4-stem model: guitar and piano are in Other
            x = x + stereo['guitar'] + stereo['piano']
        if err is not None and k == 'vocals':
            x = x * (1.0 + err)
        p = os.path.join(d, 'Song_%s.wav' % stemsets.LABEL[k])
        audio_io.write_wav(p, x, SR, 32)
        out.append((stemsets.ROLE_OF[k], p))
    info = {'model': model, 'samplerate': SR}
    stemsets.write_listing(SONG, model, out, info)
    return out


A = write_set('htdemucs', ['drums', 'bass', 'vocals', 'other'])
B = write_set('bs_roformer_sw', ['bass', 'drums', 'other', 'vocals', 'guitar', 'piano'], err=1.0)

# ------------------------------------------------------------------------------------ ids, listings, sets
p1 = {'drums': 'bs_roformer_sw', 'bass': 'bs_roformer_sw', 'vocals': 'htdemucs_ft', 'other': 'rest'}
p2 = {'other': 'rest', 'vocals': 'htdemucs_ft', 'bass': 'bs_roformer_sw', 'drums': 'bs_roformer_sw'}
check('a custom set\'s id comes from its picks, whatever their order', stemsets.custom_id(p1) == stemsets.custom_id(p2)
      and stemsets.custom_id(p1).startswith('custom_') and stemsets.custom_id(p1) != stemsets.custom_id(
          dict(p1, vocals='htdemucs')))
check('the models a set of picks needs, in order (the rest of the mix needs none)',
      stemsets.needed_models(p1) == ['bs_roformer_sw', 'htdemucs_ft'])
ss = stemsets.sets(SONG)
check('the song\'s sets: one per model split, in the picker\'s order', [s['id'] for s in ss] ==
      ['htdemucs', 'bs_roformer_sw'], [s['id'] for s in ss])
os.rename(B[0][1], B[0][1] + '.gone')
check('a set with a missing file is not offered', [s['id'] for s in stemsets.sets(SONG)] == ['htdemucs'] and
      stemsets.read_listing(SONG, 'bs_roformer_sw') is None)
os.rename(B[0][1] + '.gone', B[0][1])

# ------------------------------------------------------------------------------------ the residual level
ra = stemsets.set_residual(A, mix, SR, read)
rb = stemsets.set_residual(B, mix, SR, read)
ev = 10 * np.log10(np.mean(stereo['vocals'].astype(np.float64) ** 2) / np.mean(mix.astype(np.float64) ** 2))
check('the residual level: a set that adds up to the mix sits far below it (%.0f dB)' % ra, ra < -80.0)
check('... a set with its vocals twice as loud shows them: %.1f dB (the vocals are %.1f dB under the mix)' % (
    rb, ev), abs(rb - ev) < 0.2)
check('... and in words: %r' % stemsets.residual_text(-41.2), stemsets.residual_text(-41.2) ==
      'adds up to the mix within -41 dB')
rb_net = separate.residual_db(mix.T, np.stack([read(p)[0].T for _, p in B]))
check('the splitters\' own residual (separate.residual_db) agrees with the stem sets\' (%.1f dB)' % rb_net,
      abs(rb_net - rb) < 0.15)

# ------------------------------------------------------------------------------------ a set stem by stem
picks = {'drums': 'bs_roformer_sw', 'bass': 'htdemucs', 'vocals': 'htdemucs', 'guitar': 'bs_roformer_sw',
         'other': 'rest'}
sid, stems, info = stemsets.assemble(SONG, picks, {'htdemucs': A, 'bs_roformer_sw': B}, mix, SR, 'Song',
                                     audio_io.write_wav, read)
roles_ = [r for r, _ in stems]
check('per stem: each stem comes from its model (%s)' % ', '.join(roles_), roles_ == ['DRUMS', 'BASS', 'VOCALS',
                                                                                     'GUITAR', 'OTHER'])
same = all(np.allclose(read(p)[0], read(dict(src)[r])[0]) for (r, p), src in
           zip(stems[:4], [B, A, A, B]))
check('... the chosen stems are the models\' own files (linked, not split again)', same)
r_custom = stemsets.set_residual(stems, mix, SR, read)
oth = read(dict(stems)['OTHER'])[0]
want_other = mix - stereo['drums'] - stereo['bass'] - stereo['vocals'] - stereo['guitar']
check('... Other is the rest of the mix: the set adds up to the song (%.0f dB)' % r_custom,
      r_custom < -80.0 and np.allclose(oth, want_other, atol=1e-4))
check('... a set without Keys keeps the piano in Other', np.allclose(oth, stereo['other'] + stereo['piano'],
                                                                    atol=1e-4))
stemsets.write_listing(SONG, sid, stems, dict(info, residual_db=r_custom))
check('... and it is a set of the song like the models\' (%s)' % sid, sid in [s['id'] for s in stemsets.sets(SONG)])

# ------------------------------------------------------------------------------------ analyses per settings
for f, txt in (('analysis.json', '{"a": 1}'), ('arrays.npz', 'x1'), ('cache_key.txt', 'key-1')):
    open(os.path.join(SONG, f), 'w').write(txt)
stemsets.save_analysis(SONG, 'key-1')
for f, txt in (('analysis.json', '{"a": 2}'), ('arrays.npz', 'x2'), ('cache_key.txt', 'key-2')):
    open(os.path.join(SONG, f), 'w').write(txt)
stemsets.save_analysis(SONG, 'key-2')
ok = stemsets.restore_analysis(SONG, 'key-1')
check('switching back to a set restores its analysis (no new analysis)', ok and
      open(os.path.join(SONG, 'analysis.json')).read() == '{"a": 1}' and
      open(os.path.join(SONG, 'cache_key.txt')).read() == 'key-1')
check('... a key never analysed restores nothing', not stemsets.restore_analysis(SONG, 'key-3'))
for i in range(stemsets.KEEP_ANALYSES + 3):
    open(os.path.join(SONG, 'cache_key.txt'), 'w').write('k%d' % i)
    stemsets.save_analysis(SONG, 'k%d' % i)
check('... the newest %d analyses are kept' % stemsets.KEEP_ANALYSES,
      len(os.listdir(os.path.join(SONG, 'analyses'))) == stemsets.KEEP_ANALYSES)

# ------------------------------------------------------------------------------------ DrumSep's pieces
drums = dict(A)['DRUMS']
copy = os.path.join(TMP, 'drums_copy.wav')
shutil.copy(drums, copy)
fp = stemsets.audio_fingerprint(drums)
check('the same drums (a copy, another set\'s) are recognised: one DrumSep split for both',
      fp == stemsets.audio_fingerprint(copy) and fp != stemsets.audio_fingerprint(dict(A)['BASS']))
pieces = []
for r in ('KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST'):
    d = stemsets.drumsep_dir(SONG, fp)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'Song_%s.wav' % r.title())
    audio_io.write_wav(p, np.zeros((100, 2)), SR, 16)
    pieces.append((r, p))
stemsets.write_drumsep(SONG, fp, pieces, {'model': models.DRUMSEP})
check('DrumSep\'s pieces are kept per drums stem', stemsets.read_drumsep(SONG, fp)['stems'] == pieces)
check('wav_seconds reads a WAV\'s length from its header', abs(stemsets.wav_seconds(drums) - 4.0) < 1e-6)

# ------------------------------------------------------------------------------------ analysis rules for pieces
srcs = {r: channels.Source(r, x, SR) for r, x in (('DRUMS', stereo['drums']), ('BASS', stereo['bass']),
                                                  ('KICK', stereo['drums']), ('SNARE', 0 * stereo['drums']),
                                                  ('DRUMREST', 0.1 * stereo['drums']))}
m = analyze._make_mix(srcs)
want = stereo['drums'] + stereo['bass']
check('a stem sum with drum pieces counts the drums once', np.allclose(m.stereo[:len(want)], want, atol=1e-5))
roles_p = ['MIX', 'DRUMS', 'BASS', 'KICK', 'SNARE', 'HIHAT', 'TOMS', 'CYMBALS', 'DRUMREST']
sp_ds = {s['name']: s for s in channels.default_specs(roles_p, drumsep=True)}
sp_im = {s['name']: s for s in channels.default_specs(roles_p)}
sp_drums = {s['name']: s for s in channels.default_specs(['MIX', 'DRUMS', 'BASS'])}
check('Split Drums: kick, snare, hats, toms and cymbals come from their own pieces',
      [sp_ds[k]['source'] for k in ('kick', 'snare', 'hats', 'toms', 'cymbals')] ==
      ['KICK', 'SNARE', 'HIHAT', 'TOMS', 'CYMBALS'] and sp_ds['drums']['source'] == 'DRUMS')
check('... with gaps short enough for a double kick or a blast beat (kick %.3f s, snare %.3f s)' % (
    sp_ds['kick']['min_gap'], sp_ds['snare']['min_gap']), sp_ds['kick']['min_gap'] <= 0.05 and
    sp_ds['snare']['min_gap'] <= 0.06)
check('... imported drum stems keep the detection they had', sp_im['kick']['min_gap'] ==
      channels.HIT_DEFAULTS['min_gap'] and sp_im['hats']['min_gap'] == 0.05)
check('... and without pieces kick, snare and hats are the drums stem\'s bands as before',
      [sp_drums[k]['source'] for k in ('kick', 'snare', 'hats')] == ['DRUMS'] * 3 and 'toms' not in sp_drums and
      'drumrest' not in sp_ds)
ov = {'kick': dict(sp_drums['kick'], sensitivity=0.9), 'snare': dict(sp_drums['snare'], source='BASS'),
      'toms': dict(sp_ds['toms'], sensitivity=0.7)}
got = {s['name']: s for s in analyze.apply_overrides(list(sp_ds.values()), ov, roles_p)}
check('tuning made on the drums stem\'s band does not replace a piece\'s detection; one on another stem stays',
      got['kick']['source'] == 'KICK' and got['kick']['sensitivity'] == sp_ds['kick']['sensitivity'] and
      got['snare']['source'] == 'BASS' and got['toms']['sensitivity'] == 0.7)
got_off = {s['name']: s for s in analyze.apply_overrides(list(sp_drums.values()),
                                                         {'kick': dict(sp_ds['kick'], sensitivity=0.9)},
                                                         ['MIX', 'DRUMS', 'BASS'])}
check('... and tuning made on the kick piece is left out once Split Drums is off (no kick piece)',
      got_off['kick']['source'] == 'DRUMS')

# a drum piece's bleed: DrumSep leaves a little of the kick in the toms piece (here 30 dB down)
sr2, dur2 = 44100, 8.0
n2 = int(sr2 * dur2)
tt = np.arange(n2) / sr2


def drum_hits(times, f0, amp, dec):
    x = np.zeros(n2)
    for t0 in times:
        i = int(t0 * sr2)
        k = np.arange(min(n2 - i, int(0.4 * sr2)))
        x[i:i + len(k)] += amp * np.sin(2 * np.pi * f0 * k / sr2) * np.exp(-k / (dec * sr2))
    return x


kick_t = np.arange(0.5, 7.6, 0.25)
tom_t = np.array([1.13, 1.38, 1.63, 5.13])
kick_a, tom_a = drum_hits(kick_t, 60.0, 0.9, 0.04), drum_hits(tom_t, 140.0, 0.5, 0.08)
bleed = 10 ** (-30 / 20.0)
st2 = lambda x: np.stack([x, x], axis=1).astype(np.float32)  # noqa: E731
srcs2 = {'DRUMS': channels.Source('DRUMS', st2(kick_a + tom_a), sr2),
         'KICK': channels.Source('KICK', st2(kick_a + bleed * tom_a), sr2),
         'TOMS': channels.Source('TOMS', st2(tom_a + bleed * kick_a), sr2)}
beats2 = {'beat_times': list(np.arange(0.5, 8.0, 0.5)), 'beat0_index': 0, 'beats_per_bar': 4}
sp2 = [s for s in channels.default_specs(['MIX', 'DRUMS', 'KICK', 'TOMS'], drumsep=True)
       if s['name'] in ('kick', 'toms')]
_, m2 = channels.compute(sp2, srcs2, 24, int(dur2 * 24), beats2)
nofl = [{k: v for k, v in s.items() if k not in ('floor_src', 'floor_db')} for s in sp2]
_, m3 = channels.compute(nofl, srcs2, 24, int(dur2 * 24), beats2)
got_t = np.asarray(m2['toms']['hit_times'])
check('Split Drums: the toms piece\'s kick bleed gives no tom hits (%d hits, %d without the floor), the real '
      'ones stay' % (m2['toms']['hits'], m3['toms']['hits']), m2['toms']['hits'] == len(tom_t) and
      m3['toms']['hits'] > len(tom_t) and np.abs(got_t - tom_t).max() < 0.03 and
      m2['kick']['hits'] == len(kick_t), m2['kick']['hits'])
sp_hi = [dict(s, sensitivity=1.0) for s in sp2 if s['name'] == 'toms']
fl_05 = channels.hit_floor(sp2[1] if sp2[1]['name'] == 'toms' else sp2[0], srcs2)
fl_10 = channels.hit_floor(sp_hi[0], srcs2)
check('... the floor follows Sensitivity (higher: quieter hits count)', fl_10 < fl_05 - 5.0, fl_05, fl_10)
check('... and imported drum stems (no DrumSep) have no floor', all('floor_src' not in s for s in
                                                                     channels.default_specs(roles_p)))

# ------------------------------------------------------------------------------------ downloads and speeds
RT = os.path.join(TMP, 'runtime')
os.makedirs(RT)
models.record_speed(RT, 'bs_roformer_sw', 90.0, 240.0, 'mps')
check('a split\'s time is remembered per minute of audio: %r' % models.speed_text(RT, 'bs_roformer_sw'),
      models.speed_text(RT, 'bs_roformer_sw') == 'about 1 min 30 s for a 4-minute song (measured)')
check('... before any split the picker shows an estimate', models.speed_text(RT, 'htdemucs_ft').endswith(
    '(estimate)'))
check('the picker\'s models: Demucs Fast / 6 stems / Best unchanged, then SW (opt-in, with its license note)',
      models.SPLIT_ORDER == ['htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw'] and
      models.info('bs_roformer_sw').get('opt_in') and 'Logic' in models.info('bs_roformer_sw')['license'] and
      models.stems_text('bs_roformer_sw') == 'bass, drums, other, vocals, guitar, keys')
check('... DrumSep\'s checkpoint and SW\'s are pinned by size and SHA-256',
      all(models.info(mid)['files'][0]['sha256'] and models.info(mid)['files'][0]['size']
          for mid in ('bs_roformer_sw', models.DRUMSEP)))
WWW = os.path.join(TMP, 'www')
os.makedirs(WWW)
blob = rng.integers(0, 255, 300000, dtype=np.uint8).tobytes()
open(os.path.join(WWW, 'w.ckpt'), 'wb').write(blob)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=WWW, **k)

    def log_message(self, *a):
        pass


os.environ['no_proxy'] = os.environ['NO_PROXY'] = '127.0.0.1,localhost'
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = 'http://127.0.0.1:%d/w.ckpt' % srv.server_address[1]
dest = os.path.join(RT, 'models', 'x', 'w.ckpt')
seen = []
download.fetch(url, dest, size=len(blob), sha256=download.sha256_of(os.path.join(WWW, 'w.ckpt')),
               progress=lambda h, tot: seen.append(h))
check('a download lands complete and checked, with progress', open(dest, 'rb').read() == blob and seen and
      seen[-1] == len(blob))
os.makedirs(os.path.dirname(dest + '2'), exist_ok=True)
open(dest + '2.part', 'wb').write(blob[:1000])       # a stopped download (this server ignores ranges: restart)
download.fetch(url, dest + '2', size=len(blob))
check('... a stopped download is picked up again (and a server that ignores ranges starts over)',
      open(dest + '2', 'rb').read() == blob and not os.path.exists(dest + '2.part'))
try:
    download.fetch(url, dest + '3', size=len(blob), sha256='0' * 64)
    bad = False
except RuntimeError:
    bad = True
check('... a checksum mismatch is refused and the file removed', bad and not os.path.exists(dest + '3') and
      not os.path.exists(dest + '3.part'))
srv.shutdown()
shutil.rmtree(TMP, ignore_errors=True)
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
