"""Stem roles from file names (Logic Pro Stem Splitter exports, StemSync names, common DAW names)."""
import os
import re

ROLES = ['MIX', 'DRUMS', 'KICK', 'SNARE', 'HIHAT', 'CYMBALS', 'TOMS', 'BASS', 'VOCALS', 'SYNTH', 'GUITAR', 'KEYS',
         'OTHER', 'FX']
ROLE_LABEL = {'MIX': 'Mix', 'DRUMS': 'Drums', 'KICK': 'Kick', 'SNARE': 'Snare', 'HIHAT': 'Hi-hat',
              'CYMBALS': 'Cymbals', 'TOMS': 'Toms', 'BASS': 'Bass', 'VOCALS': 'Vocals', 'SYNTH': 'Synth',
              'GUITAR': 'Guitar', 'KEYS': 'Keys / Piano', 'OTHER': 'Other', 'FX': 'FX',
              'DRUMREST': 'Drums (rest)'}
# DRUMREST: what DrumSep leaves of a drums stem after its pieces (so the pieces add up to the drums); never picked
# from a file name or the Import Stems dialog (not in ROLES)
DRUM_PIECES = ('KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST')

# multi-word phrases first (checked on the joined token string), then single tokens
PHRASES = [('bass drum', 'KICK'), ('hi hat', 'HIHAT'), ('high hat', 'HIHAT'), ('lead vocal', 'VOCALS'),
           ('back vocal', 'VOCALS'), ('backing vocal', 'VOCALS'), ('over heads', 'CYMBALS')]
TOKENS = {
    'DRUMS': {'drums', 'drum', 'drm', 'drms', 'perc', 'percs', 'percussion', 'kit', 'breaks', 'break', 'beat',
              'beats', 'breakbeat'},
    'KICK': {'kick', 'kicks', 'kik', 'bd'},
    'SNARE': {'snare', 'snares', 'snr', 'sd', 'clap', 'claps', 'rim'},
    'HIHAT': {'hihat', 'hihats', 'hh', 'hat', 'hats', 'shaker'},
    'CYMBALS': {'cymbal', 'cymbals', 'crash', 'ride', 'overheads', 'oh', 'cym'},
    'TOMS': {'tom', 'toms'},
    'BASS': {'bass', 'bassline', 'sub', 'subbass', '808', 'basses'},
    'VOCALS': {'vocals', 'vocal', 'vox', 'voice', 'voices', 'vocs', 'acapella', 'acappella', 'bgv', 'bv', 'choir',
               'singer', 'adlib', 'adlibs', 'chant'},
    'SYNTH': {'synth', 'synths', 'lead', 'leads', 'pad', 'pads', 'arp', 'arps', 'pluck', 'plucks', 'chords', 'stab',
              'stabs'},
    'GUITAR': {'guitar', 'guitars', 'gtr', 'gtrs', 'gtar', 'riff', 'riffs'},
    'KEYS': {'keys', 'piano', 'pianos', 'rhodes', 'organ', 'epiano', 'ep', 'wurli', 'keyboard', 'keyboards'},
    'FX': {'fx', 'sfx', 'riser', 'risers', 'impact', 'impacts', 'sweep', 'sweeps', 'whoosh', 'atmos', 'texture'},
    'OTHER': {'other', 'others', 'rest', 'residual', 'remainder', 'instrumental', 'inst', 'music', 'accompaniment',
              'no_vocals', 'novocals'},
    'MIX': {'mix', 'master', 'mastered', 'mixdown', 'full', 'fullmix', 'stereo', 'song', 'premaster', 'bounce'},
}
TOKEN_ROLE = {t: r for r, ts in TOKENS.items() for t in ts}


def tokens(name):
    s = re.sub(r'([a-z])([A-Z])', r'\1 \2', name)
    return [t for t in re.split(r'[^a-z0-9]+', s.lower()) if t]


def role_from_text(text):
    """Role of the LAST role word in text (stem suffixes come last: 'Song_1_Drums'). None if there is none."""
    toks = tokens(text)
    joined = ' '.join(toks)
    best = None
    best_pos = -1
    for ph, r in PHRASES:
        i = joined.rfind(ph)
        if i >= 0:
            pos = len(joined[:i].split())
            if pos > best_pos:
                best, best_pos = r, pos + len(ph.split()) - 1
    for i, t in enumerate(toks):
        r = TOKEN_ROLE.get(t)
        if r and i > best_pos:
            best, best_pos = r, i
    return best


SEP = r'[\s_\-\.\(\)\[\]]'


def _common_prefix(names):
    """Shared song-name prefix of a set of stem files, cut back to a word boundary. A role word at its end belongs
    to the stems ('Song_Drums' + 'Song_Drums_1'), so it is cut off too."""
    if len(names) < 2:
        return ''
    p = os.path.commonprefix(names)
    if p and p[-1].isalnum() and any(len(n) > len(p) and n[len(p)].isalnum() for n in names):
        m = re.match(r'^(.*%s)' % SEP, p)
        p = m.group(1) if m else ''
    toks = tokens(p)
    while toks and toks[-1] in TOKEN_ROLE:
        m = re.match(r'^(.*?%s*)[A-Za-z0-9]+%s*$' % (SEP, SEP), p)
        p = m.group(1) if m else ''
        toks = tokens(p)
    return p


def assign_roles(paths):
    """paths -> list of dicts {path, name, role, guessed} in input order. Logic Stem Splitter exports
    ('<Song>_Drums.wav', '<Song>_1_Vocals.wav') and a full mix dropped with them are recognised; the shared song
    name is ignored so 'Bass Cannon.wav' next to 'Bass Cannon_Drums.wav' is the mix, not the bass."""
    names = [os.path.splitext(os.path.basename(p))[0] for p in paths]
    out = []
    if len(paths) == 1:
        return [{'path': paths[0], 'name': names[0], 'role': 'MIX', 'guessed': False, 'use': True}]
    prefix = _common_prefix(names)
    for p, n in zip(paths, names):
        rest = n[len(prefix):] if prefix and n.startswith(prefix) else n
        r = role_from_text(rest) if rest.strip(' _-.()[]') else None
        if r is None and not rest.strip(' _-.()[]0123456789'):
            r = 'MIX'  # the bare song name next to its stems
        if r is None:
            r = role_from_text(n)
        out.append({'path': p, 'name': n, 'role': r, 'guessed': r is None})
    unknown = [o for o in out if o['role'] is None]
    have_mix = any(o['role'] == 'MIX' for o in out)
    if len(unknown) == len(out):
        # nothing looks like a stem: several songs were dropped at once -> the first one is the song
        for i, o in enumerate(out):
            o['role'] = 'MIX'
            o['use'] = i == 0
        return out
    if len(unknown) == 1 and not have_mix:
        unknown[0]['role'] = 'MIX'
    for o in out:
        if o['role'] is None:
            o['role'] = 'OTHER'
    # duplicates (e.g. two Logic splits 'Song_Drums' and 'Song_1_Drums'): keep the first, mark the rest unused
    seen = set()
    for o in out:
        o['use'] = o['role'] not in seen
        seen.add(o['role'])
    return out


# StemSync-compatible channel names per role
def channel_base(role):
    return {'DRUMS': 'drums', 'KICK': 'kick', 'SNARE': 'snare', 'HIHAT': 'hats', 'CYMBALS': 'cymbals',
            'TOMS': 'toms', 'BASS': 'bass', 'VOCALS': 'vocals', 'SYNTH': 'synth', 'GUITAR': 'guitar',
            'KEYS': 'keys', 'OTHER': 'other', 'FX': 'fx', 'MIX': 'mix', 'DRUMREST': 'drumrest'}[role]


def lane_of_role(role):
    """A sound strip's lane key in the Studio (the same key as its waveform and channels): channel_base for the
    song's roles ('HIHAT' -> 'hats', 'DRUMREST' -> 'drumrest'), the role in lower case otherwise ('AUD1' -> 'aud1',
    'SFX' -> 'sfx')."""
    r = str(role or '')
    try:
        return channel_base(r)
    except KeyError:
        return r.lower()
