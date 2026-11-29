"""Mixxer's audio plug-ins (Audio FX) and sound effects (SFX): names, categories, parameters, presets.

Pure Python (no numpy): the Blender UI and the background FX job both read this. The DSP is in fxdsp.py, the SFX
synthesis in fxsynth.py. Categories follow Logic Pro's Audio FX menu.

A parameter is a dict: key, label, kind ('float' | 'int' | 'enum' | 'bool'), default, lo, hi, unit, log, items
(enum: [(id, label)]), desc. In Blender they are stored as custom properties on the MX_FX object
(enum -> int index, bool -> 0/1), so they can be keyframed (Logic's plug-in automation).
"""
import math


def F(key, label, default, lo, hi, unit='', log=False, desc='', step=None, when=None):
    """when: (other_key, (values...)) - only shown while that enum has one of these values."""
    return {'key': key, 'label': label, 'kind': 'float', 'default': float(default), 'lo': float(lo),
            'hi': float(hi), 'unit': unit, 'log': bool(log), 'desc': desc, 'step': step, 'when': when}


def I(key, label, default, lo, hi, unit='', desc=''):
    return {'key': key, 'label': label, 'kind': 'int', 'default': int(default), 'lo': int(lo), 'hi': int(hi),
            'unit': unit, 'log': False, 'desc': desc}


def E(key, label, default, items, desc='', when=None):
    ids = [i[0] for i in items]
    return {'key': key, 'label': label, 'kind': 'enum', 'default': ids.index(default), 'lo': 0,
            'hi': len(items) - 1, 'items': list(items), 'unit': '', 'log': False, 'desc': desc, 'when': when}


def B(key, label, default, desc=''):
    return {'key': key, 'label': label, 'kind': 'bool', 'default': int(bool(default)), 'lo': 0, 'hi': 1,
            'unit': '', 'log': False, 'desc': desc}


# ------------------------------------------------------------------------------------ musical helpers
NOTES = [('1/2', '1/2'), ('1/4.', '1/4 dotted'), ('1/4', '1/4'), ('1/4T', '1/4 triplet'), ('1/8.', '1/8 dotted'),
         ('1/8', '1/8'), ('1/8T', '1/8 triplet'), ('1/16.', '1/16 dotted'), ('1/16', '1/16'),
         ('1/16T', '1/16 triplet'), ('1/32', '1/32')]
RATES = [('8B', '8 bars'), ('4B', '4 bars'), ('2B', '2 bars'), ('1B', '1 bar')] + NOTES
_BEATS = {'1/2': 2.0, '1/4.': 1.5, '1/4': 1.0, '1/4T': 2.0 / 3.0, '1/8.': 0.75, '1/8': 0.5, '1/8T': 1.0 / 3.0,
          '1/16.': 0.375, '1/16': 0.25, '1/16T': 1.0 / 6.0, '1/32': 0.125}


def beats_of(rate_id, bpb=4):
    """Length of one cycle (or one note) in beats."""
    if rate_id.endswith('B') and rate_id[:-1].isdigit():
        return float(rate_id[:-1]) * bpb
    return _BEATS.get(rate_id, 1.0)


ANCHORS = [('DROPS', 'Into each Drop'), ('BUILDS', 'Into each Build'), ('SECTIONS', 'Into each section'),
           ('BARS16', 'Every 16 bars'), ('BARS8', 'Every 8 bars'), ('BARS4', 'Every 4 bars'),
           ('BARS2', 'Every 2 bars'), ('BAR', 'Every bar')]
SHAPES = [('SINE', 'Sine'), ('TRI', 'Triangle'), ('SAWUP', 'Ramp up'), ('SAWDN', 'Ramp down'), ('SQUARE', 'Square'),
          ('RANDOM', 'Random S&H')]
SLOPES = [('12', '12 dB/Oct'), ('24', '24 dB/Oct'), ('36', '36 dB/Oct'), ('48', '48 dB/Oct')]
RATE_MODE = [('SYNC', 'Tempo sync'), ('FREE', 'Free (Hz)')]
OUT = F('out', 'Output', 0.0, -24.0, 24.0, 'dB', desc='Output level of the plug-in')
MIX = F('mix', 'Mix', 1.0, 0.0, 1.0, '%', desc='Dry / wet balance')


# ------------------------------------------------------------------------------------ the plug-ins
CATEGORIES = ['Amps and Pedals', 'Delay', 'Distortion', 'Dynamics', 'EQ', 'Filter', 'Imaging', 'Modulation',
              'Multi Effects', 'Pitch', 'Reverb', 'Specialized', 'Utility']     # Logic's Audio FX menu order

PLUGINS = {}


def plugin(key, name, cat, params, desc='', presets=None, graph=None, short=None):
    PLUGINS[key] = {'key': key, 'name': name, 'cat': cat, 'params': params, 'desc': desc,
                    'presets': presets or {}, 'graph': graph, 'short': short or name}


def _eq_params():
    p = [B('lc_on', 'Low Cut', 0), F('lc_freq', 'Low Cut Freq', 30, 10, 1000, 'Hz', True),
         E('lc_slope', 'Low Cut Slope', '24', SLOPES),
         B('ls_on', 'Low Shelf', 1), F('ls_freq', 'Low Shelf Freq', 80, 10, 1000, 'Hz', True),
         F('ls_gain', 'Low Shelf Gain', 0, -24, 24, 'dB'), F('ls_q', 'Low Shelf Q', 0.71, 0.1, 4, '', True)]
    for i, f in enumerate((250, 800, 2500, 6000)):
        n = i + 1
        p += [B('p%d_on' % n, 'Band %d' % n, 1), F('p%d_freq' % n, 'Band %d Freq' % n, f, 20, 20000, 'Hz', True),
              F('p%d_gain' % n, 'Band %d Gain' % n, 0, -24, 24, 'dB'),
              F('p%d_q' % n, 'Band %d Q' % n, 1.0, 0.1, 12, '', True)]
    p += [B('hs_on', 'High Shelf', 1), F('hs_freq', 'High Shelf Freq', 10000, 500, 20000, 'Hz', True),
          F('hs_gain', 'High Shelf Gain', 0, -24, 24, 'dB'), F('hs_q', 'High Shelf Q', 0.71, 0.1, 4, '', True),
          B('hc_on', 'High Cut', 0), F('hc_freq', 'High Cut Freq', 18000, 200, 22000, 'Hz', True),
          E('hc_slope', 'High Cut Slope', '24', SLOPES), F('gain', 'Gain', 0, -24, 24, 'dB')]
    return p


EQ_BANDS = [('lc', 'cut_lo'), ('ls', 'shelf_lo'), ('p1', 'bell'), ('p2', 'bell'), ('p3', 'bell'), ('p4', 'bell'),
            ('hs', 'shelf_hi'), ('hc', 'cut_hi')]

plugin('channel_eq', 'Channel EQ', 'EQ', _eq_params(), graph='eq',
       desc='Eight-band EQ like Logic\'s Channel EQ: low / high cut, shelves and four bells',
       presets={'Flat': {},
                'Bass Boost': {'ls_gain': 6.0, 'ls_freq': 70.0, 'p1_gain': -2.0, 'p1_freq': 300.0},
                'Kick Punch': {'ls_gain': 4.0, 'ls_freq': 60.0, 'p1_gain': -4.0, 'p1_freq': 320.0, 'p1_q': 1.4,
                               'p3_gain': 4.0, 'p3_freq': 3500.0, 'p3_q': 1.2},
                'Bright Air': {'hs_gain': 6.0, 'hs_freq': 9000.0, 'p4_gain': 2.0, 'p4_freq': 5000.0},
                'Mud Cut': {'p1_gain': -6.0, 'p1_freq': 300.0, 'p1_q': 1.2, 'lc_on': 1, 'lc_freq': 35.0},
                'Telephone': {'lc_on': 1, 'lc_freq': 400.0, 'lc_slope': 2, 'hc_on': 1, 'hc_freq': 3200.0,
                              'hc_slope': 2, 'p2_gain': 6.0, 'p2_freq': 1200.0, 'p2_q': 1.0, 'ls_gain': 0.0},
                'Vocal Presence': {'lc_on': 1, 'lc_freq': 90.0, 'p2_gain': -2.5, 'p2_freq': 500.0,
                                   'p3_gain': 3.5, 'p3_freq': 3000.0, 'hs_gain': 3.0},
                'De-Harsh': {'p3_gain': -4.0, 'p3_freq': 3200.0, 'p3_q': 2.0, 'p4_gain': -3.0, 'p4_freq': 7000.0}})

plugin('autofilter', 'AutoFilter', 'Filter', [
    E('mode', 'Type', 'LP24', [('LP24', 'Lowpass 24'), ('LP12', 'Lowpass 12'), ('HP24', 'Highpass 24'),
                               ('HP12', 'Highpass 12'), ('BP', 'Bandpass'), ('NOTCH', 'Notch')]),
    F('cutoff', 'Cutoff', 1200, 20, 20000, 'Hz', True), F('reso', 'Resonance', 0.35, 0, 1, '%'),
    E('mod', 'Modulation', 'LFO', [('LFO', 'LFO'), ('ENV', 'Envelope'), ('BUILD', 'Build sweep'),
                                  ('KICK', 'Kick duck'), ('OFF', 'Off')],
      desc='What moves the cutoff: a tempo-synced LFO, the track\'s level, the song\'s builds (opens into each '
           'drop) or the kicks'),
    E('rate', 'Rate', '1/4', RATES, when=('mod', ('LFO',))),
    E('shape', 'Shape', 'SINE', SHAPES, when=('mod', ('LFO',))),
    F('depth', 'Depth', 2.0, 0, 8, 'oct', desc='How far the cutoff moves (octaves)'),
    F('drive', 'Drive', 0.0, 0, 1, '%'), MIX, OUT], graph='filter',
    desc='Resonant filter with a tempo-synced LFO, envelope, build sweep or kick ducking',
    presets={'Slow Sweep': {'mode': 0, 'cutoff': 400.0, 'reso': 0.3, 'mod': 0, 'rate': 1, 'depth': 4.0},
             'Wobble 1/8': {'mode': 0, 'cutoff': 260.0, 'reso': 0.65, 'mod': 0, 'rate': 9, 'depth': 3.2},
             'Build Riser (High-pass)': {'mode': 2, 'cutoff': 30.0, 'reso': 0.35, 'mod': 2, 'depth': 6.0},
             'Build Opener (Low-pass)': {'mode': 0, 'cutoff': 180.0, 'reso': 0.45, 'mod': 2, 'depth': 6.5},
             'Kick Duck Filter': {'mode': 1, 'cutoff': 5000.0, 'reso': 0.2, 'mod': 3, 'depth': 2.5},
             'Auto-Wah': {'mode': 4, 'cutoff': 450.0, 'reso': 0.7, 'mod': 1, 'depth': 3.0},
             'Telephone Band': {'mode': 4, 'cutoff': 1400.0, 'reso': 0.25, 'mod': 4},
             'Underwater': {'mode': 0, 'cutoff': 380.0, 'reso': 0.2, 'mod': 4}})

plugin('stereo_delay', 'Stereo Delay', 'Delay', [
    E('time_mode', 'Time', 'SYNC', [('SYNC', 'Tempo sync'), ('MS', 'Milliseconds')]),
    E('left', 'Left', '1/8.', NOTES, when=('time_mode', ('SYNC',))),
    E('right', 'Right', '1/4', NOTES, when=('time_mode', ('SYNC',))),
    F('left_ms', 'Left ms', 300, 1, 2000, 'ms', True, when=('time_mode', ('MS',))),
    F('right_ms', 'Right ms', 450, 1, 2000, 'ms', True, when=('time_mode', ('MS',))),
    F('feedback', 'Feedback', 0.35, 0, 0.95, '%'), F('crossfeed', 'Crossfeed', 0.0, 0, 1, '%',
                                                     desc='Feeds each side into the other (ping-pong)'),
    F('lowcut', 'Low Cut', 150, 20, 2000, 'Hz', True), F('highcut', 'High Cut', 6000, 1000, 20000, 'Hz', True),
    F('mix', 'Mix', 0.3, 0, 1, '%'), OUT], graph='delay',
    desc='Two tempo-synced delays with feedback, crossfeed (ping-pong) and filters on the echoes',
    presets={'Ping Pong 1/8': {'left': 5, 'right': 2, 'feedback': 0.45, 'crossfeed': 0.85, 'mix': 0.3},
             'Dotted Eighth': {'left': 4, 'right': 4, 'feedback': 0.4, 'mix': 0.28},
             'Slapback': {'time_mode': 1, 'left_ms': 95.0, 'right_ms': 115.0, 'feedback': 0.08, 'mix': 0.35},
             'Dub Echo': {'left': 1, 'right': 1, 'feedback': 0.68, 'highcut': 2400.0, 'lowcut': 250.0, 'mix': 0.4},
             'Wide Doubler': {'time_mode': 1, 'left_ms': 12.0, 'right_ms': 19.0, 'feedback': 0.0, 'mix': 0.5}})

plugin('tape_delay', 'Tape Delay', 'Delay', [
    E('time', 'Time', '1/4', NOTES), F('feedback', 'Feedback', 0.45, 0, 0.95, '%'),
    F('wow', 'Wow', 0.3, 0, 1, '%'), F('flutter', 'Flutter', 0.2, 0, 1, '%'),
    F('tone', 'Tone', 4000, 500, 16000, 'Hz', True), F('sat', 'Saturation', 0.3, 0, 1, '%'),
    F('mix', 'Mix', 0.3, 0, 1, '%'), OUT], graph='delay',
    desc='Warm echoes with wow, flutter and saturation that darken as they repeat',
    presets={'Classic Tape': {}, 'Warped Dub': {'time': 1, 'feedback': 0.7, 'wow': 0.7, 'tone': 2200.0},
             'Short Slap': {'time': 8, 'feedback': 0.15, 'mix': 0.35}})

plugin('echo', 'Echo', 'Delay', [E('time', 'Time', '1/4', NOTES), F('feedback', 'Repeats', 0.4, 0, 0.95, '%'),
                                 F('mix', 'Mix', 0.35, 0, 1, '%'), OUT], graph='delay',
       desc='A simple tempo-synced echo')

ROOMS = [('ROOM', 'Room'), ('PLATE', 'Plate'), ('HALL', 'Hall'), ('CHAMBER', 'Chamber'), ('CATHEDRAL', 'Cathedral'),
         ('AMBIENCE', 'Ambience')]
plugin('space', 'Space Reverb', 'Reverb', [
    E('room', 'Space', 'HALL', ROOMS), F('decay', 'Decay', 2.2, 0.1, 20, 's', True),
    F('predelay', 'Pre-Delay', 20, 0, 250, 'ms'), F('size', 'Size', 0.6, 0, 1, '%'),
    F('damping', 'Damping', 0.5, 0, 1, '%', desc='How much faster the highs die away'),
    F('lowcut', 'Low Cut', 120, 20, 2000, 'Hz', True), F('highcut', 'High Cut', 9000, 1000, 20000, 'Hz', True),
    F('width', 'Width', 1.0, 0, 1.5, '%'),
    B('reverse', 'Reverse', 0, desc='Reverse reverb: the tail swells up into each sound'),
    F('mix', 'Mix', 0.25, 0, 1, '%'), OUT], graph='reverb',
    desc='Convolution reverb with rooms, plates, halls and cathedrals (and a reverse-swell mode)',
    presets={'Small Room': {'room': 0, 'decay': 0.6, 'predelay': 4.0, 'size': 0.3, 'mix': 0.2},
             'Vocal Plate': {'room': 1, 'decay': 1.8, 'predelay': 30.0, 'damping': 0.35, 'mix': 0.22},
             'Big Hall': {'room': 2, 'decay': 3.5, 'predelay': 35.0, 'size': 0.85, 'mix': 0.3},
             'Cathedral Wash': {'room': 4, 'decay': 9.0, 'predelay': 60.0, 'size': 1.0, 'damping': 0.65, 'mix': 0.45},
             'Reverse Swell': {'room': 2, 'decay': 2.5, 'reverse': 1, 'mix': 0.45},
             'Ambience': {'room': 5, 'decay': 0.9, 'predelay': 8.0, 'size': 0.45, 'mix': 0.18}})

plugin('overdrive', 'Overdrive', 'Distortion', [
    F('drive', 'Drive', 12, 0, 40, 'dB'), F('tone', 'Tone', 5000, 300, 20000, 'Hz', True), MIX,
    F('out', 'Output', -6, -24, 24, 'dB')], desc='Warm, tube-like overdrive')
plugin('distortion', 'Distortion', 'Distortion', [
    E('type', 'Type', 'TUBE', [('TUBE', 'Tube'), ('HARD', 'Hard clip'), ('FUZZ', 'Fuzz'), ('FOLD', 'Wavefold'),
                               ('RECT', 'Rectify'), ('TAPE', 'Tape')]),
    F('drive', 'Drive', 18, 0, 48, 'dB'), F('bias', 'Asymmetry', 0.0, -0.5, 0.5),
    F('tone', 'Tone', 8000, 300, 20000, 'Hz', True), MIX, F('out', 'Output', -8, -36, 12, 'dB')],
    desc='Six kinds of distortion from soft tube to wavefolding',
    presets={'Crunch': {'type': 0, 'drive': 14.0}, 'Hard Clip': {'type': 1, 'drive': 22.0, 'out': -12.0},
             'Fuzz Box': {'type': 2, 'drive': 30.0, 'tone': 3500.0, 'out': -16.0},
             'Wavefolder': {'type': 3, 'drive': 20.0, 'out': -10.0},
             'Octave Rectify': {'type': 4, 'drive': 10.0, 'mix': 0.6}})
plugin('bitcrusher', 'Bitcrusher', 'Distortion', [
    F('bits', 'Resolution', 8, 1, 24, 'bit'), F('downsample', 'Downsample', 4, 1, 64, 'x', True),
    F('drive', 'Drive', 0, 0, 24, 'dB'), E('mode', 'Clip Mode', 'CLIP', [('CLIP', 'Clip'), ('FOLD', 'Fold'),
                                                                         ('WRAP', 'Wrap')]), MIX, OUT],
    desc='Lower the bit depth and the sample rate: crunchy digital grit',
    presets={'8-bit Game': {'bits': 6.0, 'downsample': 6.0}, 'Subtle Grit': {'bits': 12.0, 'downsample': 2.0,
                                                                             'mix': 0.5},
             'Destroyed': {'bits': 3.0, 'downsample': 24.0, 'drive': 12.0, 'mode': 1}})
plugin('saturation', 'Saturation', 'Distortion', [
    F('drive', 'Drive', 6, 0, 24, 'dB'), F('warmth', 'Warmth', 0.4, 0, 1, '%'),
    F('tilt', 'Tone Tilt', 0.0, -1, 1, desc='Darker (-) or brighter (+)'), MIX, OUT],
    desc='Gentle tape / tube saturation that thickens without obvious distortion')

plugin('amp', 'Amp', 'Amps and Pedals', [
    E('model', 'Model', 'CRUNCH', [('CLEAN', 'Clean'), ('CRUNCH', 'Crunch'), ('LEAD', 'Lead'), ('FUZZ', 'Fuzz Stack')]),
    F('gain', 'Gain', 0.5, 0, 1, '%'), F('bass', 'Bass', 0.0, -12, 12, 'dB'), F('mid', 'Mid', 0.0, -12, 12, 'dB'),
    F('treble', 'Treble', 0.0, -12, 12, 'dB'), F('presence', 'Presence', 0.3, 0, 1, '%'),
    B('cab', 'Cabinet', 1, desc='Speaker cabinet: takes off the fizz like a real amp'), MIX,
    F('out', 'Output', -6, -36, 12, 'dB')], desc='Guitar amp and speaker cabinet: clean, crunch, lead, fuzz',
    presets={'Clean Shimmer': {'model': 0, 'gain': 0.3, 'treble': 3.0}, 'Classic Crunch': {'model': 1, 'gain': 0.55},
             'Screaming Lead': {'model': 2, 'gain': 0.8, 'mid': 4.0, 'out': -10.0},
             'Fuzz Wall': {'model': 3, 'gain': 0.9, 'bass': 4.0, 'out': -12.0}})

plugin('compressor', 'Compressor', 'Dynamics', [
    F('threshold', 'Threshold', -18, -60, 0, 'dB'), F('ratio', 'Ratio', 4, 1, 20, ':1', True),
    F('attack', 'Attack', 10, 0.1, 200, 'ms', True), F('release', 'Release', 120, 5, 2000, 'ms', True),
    F('knee', 'Knee', 6, 0, 24, 'dB'), F('makeup', 'Make-Up', 0, -12, 24, 'dB'),
    B('auto_gain', 'Auto Gain', 1), F('sc_hp', 'Sidechain HP', 20, 20, 500, 'Hz', True), MIX, OUT],
    graph='comp', desc='Smooths the level (and adds punch): threshold, ratio, attack, release',
    presets={'Gentle Glue': {'threshold': -14.0, 'ratio': 2.0, 'attack': 30.0, 'release': 200.0},
             'Punchy Drums': {'threshold': -20.0, 'ratio': 5.0, 'attack': 25.0, 'release': 80.0, 'knee': 3.0},
             'Squash': {'threshold': -32.0, 'ratio': 12.0, 'attack': 1.0, 'release': 60.0},
             'Vocal Leveler': {'threshold': -22.0, 'ratio': 3.0, 'attack': 5.0, 'release': 150.0},
             'Parallel (NY)': {'threshold': -34.0, 'ratio': 10.0, 'attack': 3.0, 'release': 90.0, 'mix': 0.4}})
plugin('limiter', 'Limiter', 'Dynamics', [
    F('gain', 'Input Gain', 0, 0, 24, 'dB'), F('ceiling', 'Ceiling', -0.3, -12, 0, 'dB'),
    F('release', 'Release', 80, 1, 1000, 'ms', True), F('lookahead', 'Lookahead', 3, 0.5, 10, 'ms')],
    graph='comp', desc='Keeps peaks under the ceiling: louder without clipping',
    presets={'Safe': {}, 'Loud': {'gain': 6.0, 'release': 50.0}, 'Brickwall': {'gain': 10.0, 'release': 30.0}})
plugin('noise_gate', 'Noise Gate', 'Dynamics', [
    F('threshold', 'Threshold', -40, -90, 0, 'dB'), F('reduction', 'Reduction', -80, -100, 0, 'dB'),
    F('attack', 'Attack', 1, 0.1, 50, 'ms', True), F('hold', 'Hold', 30, 0, 500, 'ms'),
    F('release', 'Release', 100, 5, 2000, 'ms', True)], graph='comp',
    desc='Silences everything quieter than the threshold (tightens drums, cuts tails)')
plugin('enveloper', 'Enveloper', 'Dynamics', [
    F('attack', 'Attack', 0.0, -1, 1, '%', desc='Boost (+) or soften (-) the start of each hit'),
    F('sustain', 'Sustain', 0.0, -1, 1, '%', desc='Boost (+) or shorten (-) what rings after the hit'), OUT],
    desc='Transient shaper: punchier or softer hits, longer or shorter tails',
    presets={'More Punch': {'attack': 0.6}, 'Tight': {'attack': 0.3, 'sustain': -0.6},
             'Roomy': {'sustain': 0.6}, 'Soft': {'attack': -0.6}})
plugin('multipressor', 'Multipressor', 'Dynamics', [
    F('depth', 'Depth', 0.5, 0, 1, '%'), F('time', 'Time', 1.0, 0.1, 10, 'x', True),
    F('upward', 'Upward', 0.5, 0, 1, '%', desc='Lifts the quiet details in every band'),
    F('low_x', 'Low / Mid', 150, 40, 1000, 'Hz', True), F('high_x', 'Mid / High', 3000, 1000, 12000, 'Hz', True),
    F('low_gain', 'Low Gain', 0, -12, 12, 'dB'), F('mid_gain', 'Mid Gain', 0, -12, 12, 'dB'),
    F('high_gain', 'High Gain', 0, -12, 12, 'dB'), MIX, OUT],
    desc='Three-band upward and downward compression (the "OTT" sound)',
    presets={'OTT Light': {'depth': 0.35}, 'OTT Full': {'depth': 1.0, 'upward': 0.8}})

plugin('chorus', 'Chorus', 'Modulation', [
    F('rate', 'Rate', 0.6, 0.05, 8, 'Hz', True), F('depth', 'Depth', 0.4, 0, 1, '%'),
    I('voices', 'Voices', 2, 1, 4), F('delay', 'Delay', 18, 5, 40, 'ms'), F('width', 'Width', 1.0, 0, 1, '%'),
    F('mix', 'Mix', 0.5, 0, 1, '%'), OUT], desc='Thickens and widens with detuned copies')
plugin('flanger', 'Flanger', 'Modulation', [
    E('rate_mode', 'Rate Mode', 'SYNC', RATE_MODE), E('rate', 'Rate', '1B', RATES, when=('rate_mode', ('SYNC',))),
    F('rate_hz', 'Rate Hz', 0.25, 0.02, 10, 'Hz', True, when=('rate_mode', ('FREE',))), F('depth', 'Depth', 0.7, 0, 1, '%'),
    F('delay', 'Delay', 2.0, 0.2, 10, 'ms'), F('feedback', 'Feedback', 0.5, -0.9, 0.9, '%'),
    F('mix', 'Mix', 0.5, 0, 1, '%'), OUT], desc='The jet-plane sweep')
plugin('phaser', 'Phaser', 'Modulation', [
    E('rate_mode', 'Rate Mode', 'SYNC', RATE_MODE), E('rate', 'Rate', '1/2', RATES, when=('rate_mode', ('SYNC',))),
    F('rate_hz', 'Rate Hz', 0.4, 0.02, 10, 'Hz', True, when=('rate_mode', ('FREE',))), F('depth', 'Depth', 0.8, 0, 1, '%'),
    E('stages', 'Stages', '6', [('4', '4'), ('6', '6'), ('8', '8'), ('12', '12')]),
    F('center', 'Center', 800, 100, 5000, 'Hz', True), F('feedback', 'Feedback', 0.4, 0, 0.9, '%'),
    F('mix', 'Mix', 0.5, 0, 1, '%'), OUT], desc='Sweeping notches: swirly, liquid movement')
plugin('tremolo', 'Tremolo', 'Modulation', [
    E('rate_mode', 'Rate Mode', 'SYNC', RATE_MODE), E('rate', 'Rate', '1/8', RATES, when=('rate_mode', ('SYNC',))),
    F('rate_hz', 'Rate Hz', 4.0, 0.1, 20, 'Hz', True, when=('rate_mode', ('FREE',))), F('depth', 'Depth', 0.6, 0, 1, '%'),
    E('shape', 'Shape', 'SINE', [('SINE', 'Sine'), ('TRI', 'Triangle'), ('SQUARE', 'Square'),
                                 ('SAWDN', 'Ramp down')]),
    F('stereo', 'Stereo Phase', 0, 0, 180, 'deg', desc='180 = autopan (left and right take turns)'),
    F('smooth', 'Smoothing', 0.25, 0, 1, '%')], graph='lfo',
    desc='Rhythmic volume pulsing (or autopan with stereo phase 180)',
    presets={'Pulse 1/8': {}, 'Autopan 1/4': {'rate': 6, 'stereo': 180.0, 'depth': 0.8},
             'Chop 1/16': {'rate': 12, 'shape': 2, 'depth': 1.0, 'smooth': 0.1}})
plugin('ringmod', 'Ring Mod', 'Modulation', [
    F('freq', 'Frequency', 220, 1, 5000, 'Hz', True), F('mix', 'Mix', 0.5, 0, 1, '%'), OUT],
    desc='Metallic, robotic tones (ring modulation)')

plugin('pitch_shifter', 'Pitch Shifter', 'Pitch', [
    F('semitones', 'Semitones', 0, -24, 24, 'st', step=1.0), F('cents', 'Cents', 0, -100, 100, 'ct'),
    F('mix', 'Mix', 1.0, 0, 1, '%'), OUT], desc='Shift the pitch without changing the timing',
    presets={'Octave Up': {'semitones': 12.0}, 'Octave Down': {'semitones': -12.0},
             'Fifth Up (layer)': {'semitones': 7.0, 'mix': 0.4}, 'Detune': {'cents': 15.0, 'mix': 0.5}})

plugin('stereo_imager', 'Stereo Imager', 'Imaging', [
    F('width', 'Width', 1.0, 0, 2, '%', desc='0 = mono, 1 = as is, 2 = extra wide'),
    F('pan', 'Pan', 0.0, -1, 1), F('mono_bass', 'Mono Bass', 0, 0, 500, 'Hz',
                                   desc='Everything below this is mono (0 = off)'),
    F('spread', 'Spread', 0.0, 0, 1, '%', desc='Spreads a mono sound across the stereo field')],
    desc='Width, pan, mono bass and stereo spread (like Logic\'s Direction Mixer and Stereo Spread)')

plugin('exciter', 'Exciter', 'Specialized', [
    F('freq', 'Frequency', 4000, 1000, 12000, 'Hz', True), F('harmonics', 'Harmonics', 0.4, 0, 1, '%'),
    F('mix', 'Mix', 0.5, 0, 1, '%')], desc='Adds sparkle: new high harmonics')
plugin('subbass', 'SubBass', 'Specialized', [
    F('freq', 'Center', 70, 30, 150, 'Hz', True), F('amount', 'Amount', 0.5, 0, 1, '%'), OUT],
    desc='Generates a sub octave under the bass')
plugin('lofi', 'Lo-Fi', 'Specialized', [
    F('bits', 'Bits', 10, 3, 16, 'bit'), F('downsample', 'Downsample', 3, 1, 16, 'x'),
    F('bandwidth', 'Bandwidth', 4500, 800, 16000, 'Hz', True), F('wow', 'Wow', 0.3, 0, 1, '%'),
    F('crackle', 'Crackle', 0.3, 0, 1, '%'), F('noise', 'Noise', 0.1, 0, 1, '%'), MIX, OUT],
    desc='Old-record sound: crackle, hiss, wobble and a narrow band')

plugin('gain', 'Gain', 'Utility', [
    F('gain', 'Gain', 0, -48, 24, 'dB'), B('invert_l', 'Invert Left', 0), B('invert_r', 'Invert Right', 0),
    B('swap', 'Swap L/R', 0), B('mono', 'Mono', 0)], desc='Level, phase invert, swap, mono')

TRANCE_PATTERNS = {'Gate 1': 0b1011101110111011, 'Offbeats': 0b0100010001000100, 'Sixteenths': 0xFFFF,
                   'Eighths': 0b0101010101010101, 'Stutter': 0b1110111011101101, 'Half Bar': 0x00FF,
                   'Syncopated': 0b1001001010010010}
plugin('trance_gate', 'Trance Gate', 'Multi Effects', [
    I('pattern', 'Pattern', TRANCE_PATTERNS['Gate 1'], 0, 65535, desc='16 steps, on or off'),
    E('rate', 'Step', '1/16', [('1/8', '1/8'), ('1/16', '1/16'), ('1/32', '1/32'), ('1/8T', '1/8 triplet'),
                               ('1/16T', '1/16 triplet')]),
    F('depth', 'Depth', 1.0, 0, 1, '%'), F('attack', 'Attack', 2, 0, 50, 'ms'),
    F('release', 'Release', 30, 1, 500, 'ms', True)], graph='steps',
    desc='Chops the sound in a 16-step pattern, locked to the beat',
    presets={k: {'pattern': v} for k, v in TRANCE_PATTERNS.items()})
plugin('sidechain', 'Sidechain Pump', 'Multi Effects', [
    E('trigger', 'Trigger', 'BEAT', [('BEAT', 'Every beat'), ('KICK', 'Kick hits'), ('8TH', 'Every 1/8'),
                                     ('HALF', 'Every 2 beats'), ('BAR', 'Every bar')]),
    F('depth', 'Depth', 0.75, 0, 1, '%'), F('release', 'Release', 0.6, 0.05, 1, '%',
                                            desc='How long the duck lasts (of the time to the next trigger)'),
    F('curve', 'Curve', 1.8, 0.3, 5), F('attack', 'Attack', 2, 0, 30, 'ms')], graph='lfo',
    desc='The EDM "pumping": the sound ducks on every beat or kick and swells back',
    presets={'Classic Pump': {}, 'Kick Duck': {'trigger': 1, 'depth': 0.85, 'release': 0.5},
             'Gentle Breath': {'depth': 0.45, 'curve': 1.2}, 'Hard Pump 1/8': {'trigger': 2, 'depth': 0.9}})
plugin('tape_stop', 'Tape Stop', 'Multi Effects', [
    E('where', 'Where', 'DROPS', ANCHORS), F('length', 'Length', 1.0, 0.125, 8, 'beats', True),
    F('curve', 'Curve', 1.5, 0.3, 4), E('mode', 'Mode', 'STOP', [('STOP', 'Stop (brake)'),
                                                                  ('START', 'Start (spin up)')])],
    graph='events', desc='The record slows to a stop (or spins up) at the drops, sections or every few bars')
plugin('stutter', 'Stutter', 'Multi Effects', [
    E('where', 'Where', 'DROPS', ANCHORS), F('length', 'Length', 1.0, 0.25, 8, 'beats', True),
    E('slice', 'Slice', '1/16', [('1/4', '1/4'), ('1/8', '1/8'), ('1/16', '1/16'), ('1/32', '1/32'),
                                 ('1/8T', '1/8 triplet'), ('1/16T', '1/16 triplet')]),
    E('mode', 'Mode', 'REPEAT', [('REPEAT', 'Repeat'), ('ROLL', 'Roll (speeds up)')]),
    F('pitch', 'Pitch Rise', 0, -12, 24, 'st'), F('gate', 'Gate', 0.0, 0, 0.9, '%')], graph='events',
    desc='Beat-repeat stutters and rolls into the drops or every few bars',
    presets={'Repeat 1/16': {}, 'Snare Roll Riser': {'mode': 1, 'length': 4.0, 'slice': 1, 'pitch': 7.0},
             'Glitch 1/32': {'slice': 3, 'length': 0.5, 'gate': 0.3}})
plugin('reverse_fx', 'Reverse', 'Multi Effects', [
    E('where', 'Where', 'DROPS', ANCHORS), F('length', 'Length', 1.0, 0.125, 8, 'beats', True)],
    graph='events', desc='Plays the beats before the drop (or every few bars) backwards')

# Logic-style menu order inside each category
ORDER = ['amp', 'channel_eq', 'autofilter', 'stereo_delay', 'tape_delay', 'echo', 'space', 'overdrive', 'distortion',
         'bitcrusher', 'saturation', 'compressor', 'limiter', 'noise_gate', 'enveloper', 'multipressor', 'chorus',
         'flanger', 'phaser', 'tremolo', 'ringmod', 'pitch_shifter', 'stereo_imager', 'exciter', 'subbass', 'lofi',
         'gain', 'trance_gate', 'sidechain', 'tape_stop', 'stutter', 'reverse_fx']


def by_category():
    out = {c: [] for c in CATEGORIES}
    for k in ORDER:
        out[PLUGINS[k]['cat']].append(k)
    return out


def param(plug, key):
    for p in PLUGINS[plug]['params']:
        if p['key'] == key:
            return p
    raise KeyError(key)


def defaults(plug):
    return {p['key']: p['default'] for p in PLUGINS[plug]['params']}


def enum_id(plug, key, value):
    """An enum parameter's stored index -> its id."""
    p = param(plug, key)
    items = p['items']
    i = int(round(float(value)))
    return items[max(0, min(len(items) - 1, i))][0]


def resolve(plug, values):
    """Stored values (enum indexes, bools as 0/1) -> plain values for the DSP (enum ids, bools, floats).
    A value may be a per-frame list (automation): kept as a list of floats (enums / bools use its first value)."""
    return resolve_params(PLUGINS[plug]['params'], values)


def resolve_params(params, values):
    out = {}
    for p in params:
        v = values.get(p['key'], p['default'])
        if isinstance(v, (list, tuple)):
            if p['kind'] in ('enum', 'bool', 'int'):
                v = v[0] if len(v) else p['default']
            else:
                out[p['key']] = [float(x) for x in v]
                continue
        if p['kind'] == 'enum':
            items = p['items']
            out[p['key']] = items[max(0, min(len(items) - 1, int(round(float(v)))))][0]
        elif p['kind'] == 'bool':
            out[p['key']] = bool(int(round(float(v))))
        elif p['kind'] == 'int':
            out[p['key']] = int(round(float(v)))
        else:
            out[p['key']] = float(v)
    return out


def fmt(p, v):
    """Display text for a parameter value (Logic-like: 1.2 kHz, -6.0 dB, 120 ms, 35 %, 1/8)."""
    k, u = p['kind'], p['unit']
    if k == 'enum':
        i = max(0, min(len(p['items']) - 1, int(round(float(v)))))
        return p['items'][i][1]
    if k == 'bool':
        return 'On' if float(v) >= 0.5 else 'Off'
    v = float(v)
    if u == 'Hz':
        return ('%.2f kHz' % (v / 1000.0)) if v >= 10000 else ('%.1f kHz' % (v / 1000.0)) if v >= 1000 else \
            ('%.0f Hz' % v)
    if u == 'dB':
        return '%+.1f dB' % v if abs(v) >= 0.05 else '0.0 dB'
    if u == 'ms':
        return ('%.0f ms' % v) if v >= 10 else ('%.1f ms' % v)
    if u == 's':
        return '%.1f s' % v if v < 10 else '%.0f s' % v
    if u == '%':
        if p['lo'] < 0:
            return '%+.0f %%' % (100 * v)
        return '%.0f %%' % (100 * v)
    if u == 'oct':
        return '%.1f oct' % v
    if u == 'st':
        return '%+.0f st' % v if abs(v - round(v)) < 1e-6 else '%+.1f st' % v
    if u == 'ct':
        return '%+.0f ct' % v
    if u == ':1':
        return '%.1f : 1' % v
    if u == 'x':
        return '%.0fx' % v if v >= 10 else '%.1fx' % v
    if u == 'bit':
        return '%.1f bit' % v
    if u == 'deg':
        return '%.0f°' % v
    if u == 'beats':
        return ('%g beat' % v) + ('' if abs(v - 1) < 1e-6 else 's')
    if k == 'int':
        return '%d' % int(round(v))
    return '%.2f' % v


def norm(p, v):
    """Value -> 0..1 knob position (log parameters are logarithmic)."""
    lo, hi = p['lo'], p['hi']
    v = min(max(float(v), lo), hi)
    if p.get('log') and lo > 0:
        return math.log(v / lo) / math.log(hi / lo)
    return (v - lo) / (hi - lo) if hi > lo else 0.0


def denorm(p, t):
    lo, hi = p['lo'], p['hi']
    t = min(max(float(t), 0.0), 1.0)
    if p.get('log') and lo > 0:
        v = lo * (hi / lo) ** t
    else:
        v = lo + (hi - lo) * t
    if p['kind'] in ('int', 'enum', 'bool'):
        v = round(v)
    elif p.get('step'):
        v = round(v / p['step']) * p['step']
    return v


# ------------------------------------------------------------------------------------ SFX (one-shot sound effects)
SFX = {}


def sfx(key, name, params, desc='', placement='end', color=(0.8, 0.8, 0.8)):
    """placement: 'end' = the effect ends at the anchor (risers lead into the drop), 'start' = it starts there."""
    SFX[key] = {'key': key, 'name': name, 'params': params, 'desc': desc, 'placement': placement,
                'color': color}


SFX_ANCHORS = [('DROPS', 'Each Drop'), ('BUILDS', 'Each Build'), ('SECTIONS', 'Each section'),
               ('BARS16', 'Every 16 bars'), ('BARS8', 'Every 8 bars'), ('BARS4', 'Every 4 bars'),
               ('BARS2', 'Every 2 bars'), ('BAR', 'Every bar'), ('PLAYHEAD', 'At the playhead')]
_COMMON = [E('where', 'Where', 'DROPS', SFX_ANCHORS), F('gain', 'Level', -6, -36, 6, 'dB'),
           F('offset', 'Offset', 0, -16, 16, 'beats', desc='Move it earlier (-) or later (+)')]
sfx('riser', 'Riser', _COMMON + [F('length', 'Length', 8, 1, 32, 'beats'),
                                 F('tone', 'Tone', 0.4, 0, 1, '%', desc='Noise (0) to synth tone (1)'),
                                 F('pitch', 'Pitch Rise', 24, 0, 48, 'st')],
    'White-noise and synth sweep that rises into the drop', 'end', (0.30, 0.70, 0.95))
sfx('downlifter', 'Downlifter', _COMMON + [F('length', 'Length', 4, 1, 16, 'beats'),
                                           F('tone', 'Tone', 0.3, 0, 1, '%')],
    'Falling sweep after the drop hits', 'start', (0.45, 0.55, 0.95))
sfx('impact', 'Impact', _COMMON + [F('length', 'Tail', 4, 1, 16, 'beats'), F('weight', 'Weight', 0.7, 0, 1, '%')],
    'Boom + crash on the downbeat of the drop', 'start', (0.95, 0.35, 0.20))
sfx('subdrop', 'Sub Drop', _COMMON + [F('length', 'Length', 2, 0.5, 8, 'beats'),
                                      F('pitch', 'Start Pitch', 60, 35, 110, 'Hz')],
    'A falling sub-bass 808 tone under the drop', 'start', (0.85, 0.25, 0.55))
sfx('reverse_crash', 'Reverse Crash', _COMMON + [F('length', 'Length', 2, 0.5, 8, 'beats')],
    'A cymbal swelling backwards into the drop', 'end', (0.95, 0.80, 0.30))
sfx('snare_roll', 'Snare Roll', _COMMON + [F('length', 'Length', 8, 2, 32, 'beats'),
                                           F('pitch', 'Pitch Rise', 7, 0, 24, 'st')],
    'Snare build: quarters to eighths to sixteenths to 32nds', 'end', (0.85, 0.85, 0.85))
sfx('laser', 'Laser Zap', _COMMON + [F('length', 'Length', 0.5, 0.125, 4, 'beats'),
                                     F('pitch', 'Start Pitch', 2400, 300, 8000, 'Hz', True)],
    'A sci-fi zap (pitch dive)', 'start', (0.35, 0.95, 0.55))
sfx('air_horn', 'Air Horn', _COMMON + [F('length', 'Length', 2, 0.5, 8, 'beats')],
    'The sound-system air horn', 'start', (0.95, 0.55, 0.15))
SFX_ORDER = ['riser', 'snare_roll', 'reverse_crash', 'impact', 'subdrop', 'downlifter', 'laser', 'air_horn']


def sfx_defaults(key):
    return {p['key']: p['default'] for p in SFX[key]['params']}


def sfx_param(key, pkey):
    for p in SFX[key]['params']:
        if p['key'] == pkey:
            return p
    raise KeyError(pkey)


def resolve_sfx(key, values):
    return resolve_params(SFX[key]['params'], values or {})
