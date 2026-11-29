"""Audio Scope: a 2D editor for the song (Editor Type > Audio Scope), drawn with the gpu module and synced to the
playhead. Views:

  Tracks       Logic's arrange window (logicui): track headers with mute / solo / volume, global tracks
               (arrangement, chords, tempo), the ruler, regions with waveforms and hits
  Mixer        Logic's mixer (logicui): EQ thumbnail, Visual FX slots, sends, React, fader, meters, mute / solo
  Control Bar  Logic's control bar (logicui): transport, LCD, solo / click / automation
  Spectrum     64-band analyzer with peak hold (stems overlaid on the mix)
  Spectrogram  frequency over time around the playhead
  Scope        oscilloscope and stereo vectorscope with a correlation meter
  LCD          bar.beat, time, tempo, key, chord and section in big type
  Overview     the whole song: waveform, sections, playhead (click to jump)

The editor is a custom node-tree type: each Audio Scope area shows a 'scope' tree whose properties hold its view
settings, so two scopes can show different views. Data comes from the MX_DATA_* meshes (no files needed).
Tracks, Mixer and Control Bar are clickable and draggable (logicui); click / drag on Spectrogram / Overview moves the
playhead; the mouse wheel zooms Tracks and nudges knobs and faders.
"""
import math
import time

import blf
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty, EnumProperty
from gpu_extras.batch import batch_for_shader

from . import bake

TREE = 'MixxerScopeTree'
MODES = [('TRACKS', 'Tracks', 'Every stem as a lane: waveform, detected hits, sections and bars', 'NLA', 0),
         ('MIXER', 'Mixer', 'Channel strips with meters, plus the StemSync channels', 'SPEAKER', 1),
         ('SPECTRUM', 'Spectrum', 'Analyzer with peak hold', 'SEQ_HISTOGRAM', 2),
         ('SPECTROGRAM', 'Spectrogram', 'Frequency over time', 'TEXTURE', 3),
         ('SCOPE', 'Scope', 'Oscilloscope and stereo vectorscope', 'SEQ_CHROMA_SCOPE', 4),
         ('LCD', 'LCD', 'Bar, beat, tempo, key, chord and section', 'TIME', 5),
         ('OVERVIEW', 'Overview', 'The whole song', 'SEQ_LUMA_WAVEFORM', 6),
         ('CONTROL', 'Control Bar', 'Transport and LCD, like Logic\'s control bar', 'PLAY', 7),
         ('SHOTS', 'Library', 'Lights, BPM cameras and camera shots as moving previews: drag them onto the tracks',
          'VIEW_CAMERA', 8)]
ZOOMS = [('1', '1 bar', ''), ('2', '2 bars', ''), ('4', '4 bars', ''), ('8', '8 bars', ''), ('16', '16 bars', ''),
         ('32', '32 bars', ''), ('64', '64 bars', ''), ('SONG', 'Whole song', '')]
ENV_RATE = 200.0

LANE_COLORS = {'sfx': (0.30, 0.78, 0.82), 'mix': (0.56, 0.62, 0.70), 'drums': (0.86, 0.62, 0.24),
               'bass': (0.26, 0.74, 0.56),
               'vocals': (0.45, 0.56, 0.96), 'other': (0.80, 0.40, 0.64), 'guitar': (0.92, 0.46, 0.26),
               'keys': (0.64, 0.80, 0.32), 'piano': (0.64, 0.80, 0.32), 'synth': (0.70, 0.50, 0.95),
               'fx': (0.55, 0.85, 0.85),
               # the drum pieces (Split Drums): shades of the Drums track's colour
               'kick': (0.92, 0.50, 0.20), 'snare': (0.94, 0.70, 0.36), 'toms': (0.80, 0.56, 0.26),
               'hats': (0.96, 0.80, 0.46), 'cymbals': (0.90, 0.76, 0.52), 'drumrest': (0.62, 0.50, 0.34)}
HIT_COLORS = {'kick': (1.0, 0.26, 0.14), 'snare': (0.96, 0.96, 0.96), 'hats': (0.45, 0.88, 1.0),
              'bass_hit': (0.45, 1.0, 0.70), 'toms': (0.96, 0.62, 0.20), 'cymbals': (0.98, 0.92, 0.50)}
DRUM_LANES = ('kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest')   # Split Drums' pieces, under Drums
SECTION_COLORS = {'Drop': (0.86, 0.12, 0.08), 'Main': (0.70, 0.22, 0.14), 'Build': (0.85, 0.50, 0.12),
                  'Intro': (0.30, 0.32, 0.36), 'Outro': (0.30, 0.32, 0.36), 'Break': (0.26, 0.36, 0.50),
                  'Verse': (0.36, 0.42, 0.56), 'Groove': (0.40, 0.40, 0.46)}
BG = (0.085, 0.088, 0.095, 1.0)
PANEL = (0.13, 0.135, 0.145, 1.0)
LANE_A = (0.115, 0.12, 0.13, 1.0)
LANE_B = (0.125, 0.13, 0.14, 1.0)
TEXT = (0.86, 0.87, 0.88, 1.0)
DIM = (0.52, 0.54, 0.57, 1.0)


def _source_items(self, context):
    items = [('mix', 'Mix', '')]
    wv = bpy.data.objects.get('MX_DATA_Wave')
    if wv is not None and wv.data is not None:
        for a in wv.data.attributes:
            n = a.name
            if n.startswith('wave_') and n not in ('wave_mix', 'wave_mix_l', 'wave_mix_r'):
                items.append((n[5:], n[5:].title(), ''))
    if items != _SRC_CACHE:  # Blender keeps pointers to these strings: only replace the list when it changes
        _SRC_CACHE[:] = items
    return _SRC_CACHE


_SRC_CACHE = []


def _catch_update(self, context):
    """Catch switched on: the views showing this tree jump to the playhead (Logic does the same)."""
    try:
        if self.mx_follow:
            for w in context.window_manager.windows:
                for a in w.screen.areas:
                    if a.type == 'NODE_EDITOR' and getattr(a.spaces.active, 'node_tree', None) == self:
                        VIEW.setdefault(a.as_pointer(), {})['catch'] = True
    except Exception:
        pass
    _tag(self, context)


SWIPES = [('SCROLL', 'Scrolls the View', 'A two-finger swipe scrolls the view: sideways along the song, up / down '
                                          'through the tracks (the playhead stays where it is). Option-swipe scrubs'),
          ('SCRUB', 'Scrubs the Song', 'A two-finger swipe sideways scrubs the song: the playhead and the visuals move '
                                       'with your fingers. Option-swipe scrolls the view')]


def _tag(self, context):
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'NODE_EDITOR':
                a.tag_redraw()


class MixxerScopeTree(bpy.types.NodeTree):
    """Audio Scope: 2D views of the song (tracks, mixer, spectrum, spectrogram, scope, LCD) synced to playback"""
    bl_idname = TREE
    bl_label = 'Audio Scope'
    bl_icon = 'IPO_SINE'

    mx_mode: EnumProperty(name='View', items=MODES, default='TRACKS', update=_tag)
    mx_source: EnumProperty(name='Source', items=_source_items, update=_tag,
                            description='Which stem the spectrum, spectrogram and scope show')
    mx_zoom: EnumProperty(name='Zoom', items=ZOOMS, default='8', update=_tag, description='Bars shown in Tracks')
    mx_follow: BoolProperty(name='Catch', default=True, update=_catch_update,
                            description='Catch Playhead (Logic): the view follows the playhead while it plays. '
                                        'Scrolling while it plays turns Catch off; click it to catch up again')
    mx_hits: BoolProperty(name='Hits', default=True, update=_tag, description='Show the hits Mixxer detected')
    mx_curves: BoolProperty(name='Curves', default=False, update=_tag,
                            description='Overlay the channel curves the visuals read (level / gate)')
    mx_overlay: BoolProperty(name='Stems', default=True, update=_tag, description='Overlay the stems on the mix')
    mx_norm: BoolProperty(name='Normalize', default=False, update=_tag,
                          description='Draw every lane at full height (off: each stem at its real level, like Logic)')
    mx_swipe: EnumProperty(name='Two-Finger Swipe', items=SWIPES, default='SCROLL', update=_tag,
                           description='What a two-finger swipe sideways does in Tracks: scroll the view (Option-swipe '
                                       'scrubs) or scrub the song (Option-swipe scrolls)')


# ------------------------------------------------------------------------------------ song data cache
class SongData:
    def __init__(self, scene):
        wv, sp, ch = (bpy.data.objects.get(n) for n in ('MX_DATA_Wave', 'MX_DATA_Spec', 'MX_DATA_Chan'))
        self.fps = float(ch.get('mx_fps', scene.render.fps))
        self.start = int(ch.get('mx_start', scene.frame_start))
        self.n = len(ch.data.vertices)
        self.wave_sr = float(wv.get('mx_wave_sr', 8000.0))
        self.bands = int(sp.get('mx_bands', 64))
        self.dur = self.n / self.fps
        self.info = bake.song(scene) or {}

        def attrs(ob, prefix, length=None):
            out = {}
            for a in ob.data.attributes:
                if a.name.startswith(prefix) and a.domain == 'POINT' and a.data_type == 'FLOAT':
                    arr = np.empty(len(ob.data.vertices), np.float32)
                    a.data.foreach_get('value', arr)
                    out[a.name[len(prefix):]] = arr
            return out
        eff = attrs(wv, 'wave_')                # what you hear (Audio FX, mutes with Visuals Follow)
        orig = attrs(wv, 'o_wave_')             # the originals that wait while those are overridden
        self.waves = {k: orig.get(k, v) for k, v in eff.items()}      # regions show the source audio, like Logic
        self.chans = attrs(ch, 'ch_')
        specs = attrs(sp, 'spec_')
        self.specs = {k: v[:self.n * self.bands].reshape(-1, self.bands) for k, v in specs.items()
                      if len(v) >= self.n * self.bands}
        blk = max(1, int(round(self.wave_sr / ENV_RATE)))

        def envs(waves):
            out = {}
            for k, v in waves.items():
                m = len(v) // blk
                if m:
                    b = v[:m * blk].reshape(m, blk)
                    out[k] = (b.min(axis=1), b.max(axis=1), np.sqrt((b * b).mean(axis=1)))
            return out
        self.env = envs(self.waves)
        self.env_eff = envs({k: v for k, v in eff.items() if k in orig}) if orig else {}
        self.env_rate = self.wave_sr / blk
        # beats and bars from the beat and bar channels (0 = bar 1, beat 0): frames where a new one starts
        beat = self.chans.get('beat')
        self.beats = []
        if beat is not None and len(beat) > 1:
            fl = np.floor(beat + 1e-4)
            idx = np.where(np.diff(fl) > 0)[0] + 1
            self.beats = [(int(i), int(fl[i])) for i in idx]
        b = self.info.get('beats') or {}
        self.bpm = float(b.get('bpm', 120.0)) or 120.0
        self.bpb = max(1, int(b.get('beats_per_bar', 4) or 4))
        self.bar_len = self.bpb * 60.0 / self.bpm
        bar = self.chans.get('bar')                 # the tempo map's bars (songs analysed before: beats / bpb)
        if bar is None and beat is not None:
            bar = beat / float(self.bpb)
        self.bars = []
        if bar is not None and len(bar) > 1:
            fl = np.floor(bar + 1e-4)
            idx = np.where(np.diff(fl) > 0)[0] + 1
            self.bars = [(int(i), int(fl[i])) for i in idx]
            if len(self.bars) > 2:
                self.bar_len = float(np.median(np.diff([f for f, _ in self.bars]))) / max(self.fps, 1e-6)
        self.bar_frames = set(f for f, _ in self.bars)
        # hits: frames where a hit channel jumps up
        self.hits = {}
        for k, v in self.chans.items():
            if k in ('kick', 'snare', 'hats', 'toms', 'cymbals') or k.endswith('_hit'):
                if len(v) < 3:
                    continue
                up = (v[1:-1] > v[:-2] + 0.04) & (v[1:-1] >= v[2:])
                f = np.where(up)[0] + 1
                self.hits[k] = (f, v[f])
        order = ['mix', 'drums'] + list(DRUM_LANES) + ['bass', 'vocals', 'guitar', 'keys', 'piano', 'synth', 'other',
                                                       'fx']
        stems = [k for k in order if k in self.waves and k not in ('mix',)]
        self.lanes = (['mix'] if 'mix' in self.waves else []) + stems
        # drum pieces that sit under the Drums track (their group); pieces imported without a drums stem don't
        self.pieces = [k for k in self.lanes if k in DRUM_LANES] if 'drums' in self.waves else []
        self.sections = self.info.get('sections', [])
        self.chords = self.info.get('chords', [])
        self.peaks = {k: float(v) for k, v in (self.info.get('wave_peaks') or {}).items()}
        self._tex = {}

    def gain(self, key):
        """Real size of a waveform relative to the mix (waveforms are stored normalized; songs analysed before
        Mixxer kept the peaks draw at full size)."""
        pm = self.peaks.get('mix') or (max(self.peaks.values()) if self.peaks else 0.0)
        if not pm or key not in self.peaks:
            return 1.0
        return max(0.0, min(1.5, self.peaks[key] / pm))

    def lane_hits(self, lane):
        if lane == 'drums' or (lane == 'mix' and 'drums' not in self.waves):
            return [h for h in ('kick', 'snare', 'hats') if h in self.hits]
        if lane == 'mix':
            return []
        if lane in DRUM_LANES:                      # a drum piece: its own hits (kick, snare, toms, hats, cymbals)
            return [lane] if lane in self.hits else []
        return [h for h in (lane + '_hit',) if h in self.hits]

    def level_at(self, key, t, win=0.05):
        e = self.env_eff.get(key) or self.env.get(key)
        if e is None:
            return 0.0, 0.0
        i1 = int(t * self.env_rate)
        i0 = max(0, i1 - max(1, int(win * self.env_rate)))
        if i1 <= 0 or i0 >= len(e[2]):
            return 0.0, 0.0
        rms = float(np.sqrt((e[2][i0:i1] ** 2).mean())) if i1 > i0 else 0.0
        j0 = max(0, i1 - int(1.0 * self.env_rate))
        pk = float(np.abs(np.concatenate([e[0][j0:i1], e[1][j0:i1]])).max()) if i1 > j0 else 0.0
        return rms, pk

    def spectro_texture(self, key, colors):
        k = (key, colors)
        if k in self._tex:
            return self._tex[k]
        S = self.specs.get(key)
        if S is None:
            return None
        n = S.shape[0]
        step = max(1, int(math.ceil(n / 8000.0)))
        S = S[::step]
        c0, c1, c2 = (np.array(c, np.float32) for c in colors)
        # the spectrum is 0..1 over -60..0 dB and a mastered song sits mostly above -25 dB: map -33..0 dB onto the
        # colour ramp with a little gamma, so the loud parts stand out from the bed
        v = np.clip((np.asarray(S, np.float32) - 0.45) / 0.55, 0.0, 1.0) ** 1.5
        v = v[..., None]
        lo = np.clip(v * 2.0, 0.0, 1.0)
        hi = np.clip(v * 2.0 - 1.0, 0.0, 1.0)
        rgb = c0 * (1 - lo) + c1 * lo
        rgb = rgb * (1 - hi) + c2 * hi
        rgba = np.concatenate([rgb, np.ones_like(v)], axis=2)       # [time, band, 4]
        img = np.ascontiguousarray(rgba.transpose(1, 0, 2))         # rows = bands (y), cols = time (x)
        h, w = img.shape[:2]
        buf = gpu.types.Buffer('FLOAT', w * h * 4, img.ravel().tolist())
        tex = gpu.types.GPUTexture((w, h), format='RGBA16F', data=buf)
        try:
            tex.filter_mode(True)
        except Exception:
            pass
        self._tex[k] = (tex, step)
        return self._tex[k]


_CACHE = {'key': None, 'data': None}


def song_data(scene):
    obs = [bpy.data.objects.get(n) for n in ('MX_DATA_Wave', 'MX_DATA_Spec', 'MX_DATA_Chan')]
    if any(o is None or o.data is None for o in obs):
        return None
    key = tuple(o.data.as_pointer() for o in obs) + (hash(scene.get('mixxer_song', '')),)
    try:                                    # live mode: the data moves on every frame
        from . import live
        key += (live.tick(),)
    except Exception:
        pass
    if _CACHE['key'] != key:
        try:
            _CACHE['data'] = SongData(scene)
            _CACHE['key'] = key
        except Exception as e:
            print('Mixxer scope: data', e)
            _CACHE['data'] = None
            _CACHE['key'] = key
    return _CACHE['data']


def invalidate():
    _CACHE['key'] = None


# ------------------------------------------------------------------------------------ drawing helpers
class Draw:
    def __init__(self, region, ui):
        self.w, self.h, self.ui = region.width, region.height, ui
        self.uni = gpu.shader.from_builtin('UNIFORM_COLOR')
        self.flat = gpu.shader.from_builtin('FLAT_COLOR')
        self.pline = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')

    def rect(self, x0, y0, x1, y1, c):
        self.rects([(x0, y0, x1, y1)], c)

    def rects(self, rs, c):
        if not rs:
            return
        v, idx = [], []
        for i, (x0, y0, x1, y1) in enumerate(rs):
            v += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            b = 4 * i
            idx += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        bt = batch_for_shader(self.uni, 'TRIS', {'pos': v}, indices=idx)
        gpu.state.blend_set('ALPHA')   # blf (text) switches blending off after every draw
        self.uni.bind()
        self.uni.uniform_float('color', c if len(c) == 4 else tuple(c) + (1.0,))
        bt.draw(self.uni)

    def colored_rects(self, rs, cols):
        if not rs:
            return
        v, cc, idx = [], [], []
        for i, ((x0, y0, x1, y1), c) in enumerate(zip(rs, cols)):
            v += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            cc += [c] * 4
            b = 4 * i
            idx += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        bt = batch_for_shader(self.flat, 'TRIS', {'pos': v, 'color': cc}, indices=idx)
        gpu.state.blend_set('ALPHA')
        self.flat.bind()
        bt.draw(self.flat)

    def segs(self, pts, c, width=1.0):
        """pts: (x, y) points, two per segment (a list or an [n, 2] float32 array)."""
        if len(pts) < 2:
            return
        if isinstance(pts, np.ndarray) and width > 1.01:
            pts = [tuple(p) for p in pts]
        gpu.state.blend_set('ALPHA')
        if width <= 1.01:
            bt = batch_for_shader(self.uni, 'LINES', {'pos': pts})
            self.uni.bind()
            self.uni.uniform_float('color', c if len(c) == 4 else tuple(c) + (1.0,))
            bt.draw(self.uni)
            return
        bt = batch_for_shader(self.pline, 'LINES', {'pos': [(x, y, 0.0) for x, y in pts]})
        self.pline.bind()
        self.pline.uniform_float('viewportSize', (self.w, self.h))
        self.pline.uniform_float('lineWidth', width)
        self.pline.uniform_float('color', c if len(c) == 4 else tuple(c) + (1.0,))
        bt.draw(self.pline)

    def strip(self, pts, c, width=1.0):
        if len(pts) < 2:
            return
        bt = batch_for_shader(self.pline, 'LINE_STRIP', {'pos': [(x, y, 0.0) for x, y in pts]})
        gpu.state.blend_set('ALPHA')
        self.pline.bind()
        self.pline.uniform_float('viewportSize', (self.w, self.h))
        self.pline.uniform_float('lineWidth', width)
        self.pline.uniform_float('color', c if len(c) == 4 else tuple(c) + (1.0,))
        bt.draw(self.pline)

    def poly(self, pts, c):
        """A convex polygon (fan from its centroid)."""
        if len(pts) < 3:
            return
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        v = [(cx, cy)] + list(pts)
        n = len(pts)
        idx = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
        bt = batch_for_shader(self.uni, 'TRIS', {'pos': v}, indices=idx)
        gpu.state.blend_set('ALPHA')
        self.uni.bind()
        self.uni.uniform_float('color', c if len(c) == 4 else tuple(c) + (1.0,))
        bt.draw(self.uni)

    def rrect(self, x0, y0, x1, y1, r, c):
        """Rounded rectangle."""
        r = max(0.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
        if r < 0.75:
            self.rect(x0, y0, x1, y1, c)
            return
        pts = []
        for cx, cy, a0 in ((x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 90.0), (x0 + r, y0 + r, 180.0),
                           (x1 - r, y0 + r, 270.0)):
            for k in range(5):
                a = math.radians(a0 + 22.5 * k)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, c)

    def rrect_line(self, x0, y0, x1, y1, r, c, width=1.0):
        r = max(0.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
        pts = []
        for cx, cy, a0 in ((x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 90.0), (x0 + r, y0 + r, 180.0),
                           (x1 - r, y0 + r, 270.0)):
            for k in range(5):
                a = math.radians(a0 + 22.5 * k)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        pts.append(pts[0])
        self.strip(pts, c, width)

    def circle(self, cx, cy, r, c, segs=24):
        self.poly([(cx + r * math.cos(2 * math.pi * k / segs), cy + r * math.sin(2 * math.pi * k / segs))
                   for k in range(segs)], c)

    def arc(self, cx, cy, r, a0, a1, c, width=2.0, segs=24):
        """An arc from angle a0 to a1 (radians, counter-clockwise)."""
        n = max(2, int(segs * abs(a1 - a0) / (2 * math.pi)) + 1)
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * k / (n - 1)), cy + r * math.sin(a0 + (a1 - a0) * k / (n - 1)))
               for k in range(n)]
        self.strip(pts, c, width)

    def tri(self, p0, p1, p2, c):
        self.poly([p0, p1, p2], c)

    def text_fit(self, x, y, s, size, c, maxw, align='LEFT'):
        """Text cut to maxw pixels (with an ellipsis)."""
        f = 0
        blf.size(f, size * self.ui)
        if blf.dimensions(f, s)[0] > maxw:
            while s and blf.dimensions(f, s + '…')[0] > maxw:
                s = s[:-1]
            s = s + '…' if s else ''
        return self.text(x, y, s, size, c, align)

    def width(self, s, size=11):
        """How wide text is (pixels)."""
        blf.size(0, size * self.ui)
        return blf.dimensions(0, s)[0]

    def text(self, x, y, s, size=11, c=TEXT, align='LEFT', vcenter=False):
        f = 0
        blf.size(f, size * self.ui)
        w, h = blf.dimensions(f, s)
        if align == 'CENTER':
            x -= w / 2
        elif align == 'RIGHT':
            x -= w
        if vcenter:
            y -= h / 2
        blf.position(f, x, y, 0)
        blf.color(f, *(c if len(c) == 4 else tuple(c) + (1.0,)))
        blf.draw(f, s)
        return w


def _accent():
    from .viz.materials import PALETTES, lin
    pal = PALETTES.get(bpy.context.scene.get('mx_palette', 'BLOOD'), PALETTES['BLOOD'])
    return tuple(min(1.0, x ** (1 / 2.2)) for x in lin(pal[0])), tuple(min(1.0, x ** (1 / 2.2)) for x in lin(pal[1]))


def _now(scene, D):
    return (scene.frame_current + scene.frame_subframe - D.start) / D.fps


# ------------------------------------------------------------------------------------ the time view (Logic-like)
# Each Tracks / Spectrogram area keeps its own view: left edge t0 and span (s), vertical scroll vy (px), track
# height zoom vz, and the Mixer its horizontal scroll mx (px). Catch Playhead (mx_follow) only moves the view while
# playing, or when the playhead jumps out of view (Return, go to bar); scrolling during playback turns it off,
# like Logic. Clicking the ruler never moves the view.
VIEW = {}


def is_playing():
    try:
        wm = bpy.context.window_manager
        return any(w.screen is not None and w.screen.is_animation_playing for w in wm.windows)
    except Exception:
        return False


def _span_of(tree, D):
    z = tree.mx_zoom if tree is not None else '8'
    return max(D.dur, 1e-3) if z == 'SONG' else int(z) * D.bar_len


def view_state(area_key, tree, D, now=None):
    v = VIEW.get(area_key)
    z = tree.mx_zoom if tree is not None else '8'
    if v is None or 't0' not in v:
        span = _span_of(tree, D)
        t0 = 0.0 if z == 'SONG' or now is None else now - 0.25 * span
        v = VIEW.setdefault(area_key, {})
        v.update({'t0': t0, 'span': span, 'vy': 0.0, 'vz': 1.0, 'mx': 0.0, 'last_now': now, 'zkey': z,
                  'prev': None})
    elif v.get('zkey') != z:        # the zoom menu in the header changed: zoom around the playhead
        v['zkey'] = z
        span = _span_of(tree, D)
        if z == 'SONG':
            v['t0'], v['span'] = 0.0, span
        else:
            zoom_to(v, span, now if now is not None and v['t0'] <= now <= v['t0'] + v['span'] else None)
    return v


def zoom_to(v, span, anchor=None, frac=None):
    """New span keeping the time `anchor` at the same place (at `frac` of the width; default: where it is now)."""
    if anchor is None:
        anchor, frac = v['t0'] + 0.5 * v['span'], 0.5
    if frac is None:
        frac = (anchor - v['t0']) / max(v['span'], 1e-9)
    v['t0'] = anchor - frac * span
    v['span'] = span


def clamp_view(v, D):
    lo_span = max(0.25 * D.bar_len, 0.25)
    hi_span = max(1.6 * D.dur, 8 * D.bar_len)
    v['span'] = min(max(v['span'], lo_span), hi_span)
    v['t0'] = min(max(v['t0'], -0.5 * v['span']), max(D.dur - 0.1 * v['span'], 0.0))
    room = max(0.0, v.get('content_h', 0.0) - v.get('avail_h', 0.0))    # the tracks scroll only when they overflow
    v['vy'] = min(max(v.get('vy', 0.0), 0.0), room)


def _window(tree, D, now, area_key=None):
    if area_key is None:
        if tree is None or tree.mx_zoom == 'SONG':
            return 0.0, max(D.dur, 1e-3)
        W = int(tree.mx_zoom) * D.bar_len
        t0 = now - 0.25 * W if tree.mx_follow else math.floor(now / W) * W
        return t0, t0 + W
    v = view_state(area_key, tree, D, now)
    span = v['span']
    if v.pop('catch', False) and not (v['t0'] <= now <= v['t0'] + span):
        v['t0'] = now - 0.25 * span
    if tree is None or tree.mx_follow:
        if is_playing():
            v['t0'] = now - 0.25 * span           # Catch: the playhead stays a quarter in
        elif v.get('last_now') is not None and abs(now - v['last_now']) > 1e-6 and \
                not (v['t0'] <= now <= v['t0'] + span):
            v['t0'] = now - 0.1 * span            # it jumped out of view (Return, go to bar): page to it
    v['last_now'] = now
    clamp_view(v, D)
    return v['t0'], v['t0'] + v['span']


def pan_view(context, area_key, tree, D, dt=0.0, dy=0.0):
    """Scroll the time view by dt seconds and the tracks by dy px. Scrolling while playing turns Catch off."""
    v = view_state(area_key, tree, D)
    if dt:
        v['t0'] += dt
        if is_playing() and tree is not None and tree.mx_follow:
            tree.mx_follow = False
    if dy:
        v['vy'] += dy
    clamp_view(v, D)
    if context is not None and context.area is not None:
        context.area.tag_redraw()


def zoom_view(context, area_key, tree, D, factor, anchor=None):
    v = view_state(area_key, tree, D)
    if anchor is None:
        now = _now(context.scene, D) if context is not None else None
        if now is not None and v['t0'] <= now <= v['t0'] + v['span']:
            anchor = now                       # Logic: zoom around the playhead when it is in view
    zoom_to(v, v['span'] * factor, anchor)
    clamp_view(v, D)
    if context is not None and context.area is not None:
        context.area.tag_redraw()


def zoom_fit(context, area_key, tree, D):
    """Z (Logic's Zoom to Fit): the whole song, every track in view; again: back to the zoom before."""
    v = view_state(area_key, tree, D)
    if v.get('prev') is not None:
        v['t0'], v['span'], v['vz'], v['vy'] = v['prev']
        v['prev'] = None
    else:
        v['prev'] = (v['t0'], v['span'], v.get('vz', 1.0), v.get('vy', 0.0))
        v['t0'], v['span'] = -0.02 * D.dur, D.dur * 1.04
        v['vz'], v['vy'] = min(1.0, v.get('fit_vz', 1.0)), 0.0
    clamp_view(v, D)
    if context is not None and context.area is not None:
        context.area.tag_redraw()


def _envelope(D, key, t0, t1, px):
    """Per-pixel (min, max) of a waveform between t0 and t1 for px columns (zeros outside the song)."""
    raw = D.waves.get(key)
    if raw is None or px <= 0:
        return None
    if (t1 - t0) * D.env_rate < px * 2:
        rate, lo_a, hi_a = D.wave_sr, raw, raw
    else:
        e = D.env[key]
        rate, lo_a, hi_a = D.env_rate, e[0], e[1]
    n = len(lo_a)
    if n < 2:
        return None
    i = np.clip(np.linspace(t0 * rate, t1 * rate, px + 1).astype(np.int64), 0, n)
    s, e = i[:-1], i[1:]
    ok = e > s
    mins = np.zeros(px, np.float32)
    maxs = np.zeros(px, np.float32)
    if ok.any():
        ss, ee = s[ok], np.minimum(e[ok], n - 1)
        idx = np.empty(2 * len(ss), np.int64)
        idx[0::2], idx[1::2] = ss, ee
        mins[ok] = np.minimum.reduceat(lo_a, idx)[0::2]
        maxs[ok] = np.maximum.reduceat(hi_a, idx)[0::2]
    return mins, maxs


# ------------------------------------------------------------------------------------ views
LAYOUT = {}


def _strips(scene):
    out = {}
    seq = scene.sequence_editor
    if seq is None:
        return out
    from .engine.roles import lane_of_role
    for s in seq.strips:
        r = s.get('mixxer')
        if r:
            out[lane_of_role(r)] = s
    return out


def _band_freq(i, n=64, fmin=30.0, fmax=16000.0):
    return fmin * (fmax / fmin) ** ((i + 0.5) / n)


def _draw_spectrum(G, D, tree, scene, area_key):
    ui = G.ui
    acc, hot = _accent()
    now = _now(scene, D)
    LAYOUT[area_key] = ('NONE',)
    G.rect(0, 0, G.w, G.h, BG)
    key = tree.mx_source if tree is not None else 'mix'
    S = D.specs.get(key)
    if S is None:
        S = D.specs.get('mix')
    if S is None:
        return
    f = min(max(int(now * D.fps), 0), len(S) - 1)
    v = S[f]
    hold = S[max(0, f - int(0.6 * D.fps)):f + 1]
    if len(hold):
        w = np.linspace(0.75, 1.0, len(hold))[:, None]
        peak = (hold * w).max(axis=0)
    else:
        peak = v
    l, r, b, t = 46 * ui, G.w - 14 * ui, 26 * ui, G.h - 24 * ui
    G.rect(l, b, r, t, (0.06, 0.062, 0.068, 1.0))
    for db in range(0, 7):
        y = b + (t - b) * db / 6.0
        G.segs([(l, y), (r, y)], (1, 1, 1, 0.05))
        G.text(l - 6 * ui, y - 4 * ui, '-%d' % (60 - db * 10), 8, DIM, align='RIGHT')
    n = len(v)
    bw = (r - l) / n
    rs, cs = [], []
    for i in range(n):
        h = float(v[i])
        x0 = l + i * bw + 1
        rs.append((x0, b, x0 + bw - 2, b + h * (t - b)))
        c = tuple(acc[k] * (1 - h) + hot[k] * h for k in range(3))
        cs.append(c + (1.0,))
    G.colored_rects(rs, cs)
    G.rects([(l + i * bw + 1, b + float(peak[i]) * (t - b) - 1.5 * ui, l + (i + 1) * bw - 1,
              b + float(peak[i]) * (t - b)) for i in range(n)], (1, 1, 1, 0.8))
    if tree is None or tree.mx_overlay:
        for k2 in D.lanes:
            if k2 in ('mix', key) or k2 not in D.specs:
                continue
            vv = D.specs[k2][f]
            pts = [(l + (i + 0.5) * bw, b + float(vv[i]) * (t - b)) for i in range(n)]
            G.strip(pts, LANE_COLORS.get(k2, (0.7, 0.7, 0.7)) + (0.85,), width=1.6)
    for hz, lab in ((50, '50'), (100, '100'), (200, '200'), (500, '500'), (1000, '1k'), (2000, '2k'), (5000, '5k'),
                    (10000, '10k')):
        i = 64 * math.log(hz / 30.0) / math.log(16000 / 30.0) - 0.5
        x = l + (i + 0.5) * bw
        G.segs([(x, b - 3 * ui), (x, b)], DIM)
        G.text(x, 10 * ui, lab, 9, DIM, align='CENTER')
    G.text(l, G.h - 16 * ui, '%s spectrum' % key.title(), 11, TEXT)
    x = l + 130 * ui
    for k2 in D.lanes:
        if (tree is None or tree.mx_overlay) and k2 not in ('mix', key) and k2 in D.specs:
            G.rect(x, G.h - 15 * ui, x + 10 * ui, G.h - 7 * ui, LANE_COLORS.get(k2, (0.7, 0.7, 0.7)) + (1.0,))
            x += G.text(x + 14 * ui, G.h - 16 * ui, k2.title(), 10, DIM) + 26 * ui


def _draw_spectrogram(G, D, tree, scene, area_key):
    ui = G.ui
    acc, hot = _accent()
    now = _now(scene, D)
    G.rect(0, 0, G.w, G.h, BG)
    key = tree.mx_source if tree is not None else 'mix'
    if key not in D.specs:
        key = 'mix'
    tx = D.spectro_texture(key, ((0.02, 0.02, 0.03), tuple(c * 0.85 for c in acc), (1.0, 0.95, 0.85)))
    if tx is None:
        return
    tex, step = tx
    l, r, b, t = 40 * ui, G.w - 8 * ui, 18 * ui, G.h - 22 * ui
    t0, t1 = _window(tree, D, now, area_key)
    LAYOUT[area_key] = ('TIME', l, r, t0, t1)
    n = tex.width
    u0, u1 = t0 * D.fps / step / n, t1 * D.fps / step / n
    sh = gpu.shader.from_builtin('IMAGE')
    bt = batch_for_shader(sh, 'TRIS', {'pos': [(l, b), (r, b), (r, t), (l, t)],
                                       'texCoord': [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]},
                          indices=[(0, 1, 2), (0, 2, 3)])
    sh.bind()
    sh.uniform_sampler('image', tex)
    bt.draw(sh)
    # outside the song: dark
    if u0 < 0:
        G.rect(l, b, l + (0 - u0) / (u1 - u0) * (r - l), t, BG)
    if u1 > 1:
        G.rect(l + (1 - u0) / (u1 - u0) * (r - l), b, r, t, BG)
    for hz, lab in ((50, '50'), (200, '200'), (1000, '1k'), (5000, '5k'), (12000, '12k')):
        y = b + (t - b) * math.log(hz / 30.0) / math.log(16000 / 30.0)
        G.segs([(l - 4 * ui, y), (l, y)], DIM)
        G.text(l - 6 * ui, y - 4 * ui, lab, 8, DIM, align='RIGHT')
    for s in D.sections:
        if t0 <= s['start'] <= t1:
            x = l + (s['start'] - t0) / (t1 - t0) * (r - l)
            G.segs([(x, b), (x, t + 4 * ui)], (1, 1, 1, 0.35))
            G.text(x + 3 * ui, t + 6 * ui, s['label'].upper() if s['label'] == 'Drop' else s['label'], 9, DIM)
    if t0 <= now <= t1:
        x = l + (now - t0) / (t1 - t0) * (r - l)
        G.segs([(x, b), (x, t)], (1, 1, 1, 0.9), width=1.5)
    G.text(l, 4 * ui, '%s  (click to jump, wheel to zoom)' % key.title(), 9, DIM)


def _draw_scope(G, D, tree, scene, area_key):
    ui = G.ui
    acc, hot = _accent()
    now = _now(scene, D)
    LAYOUT[area_key] = ('NONE',)
    G.rect(0, 0, G.w, G.h, BG)
    key = tree.mx_source if tree is not None else 'mix'
    wv = D.waves.get(key) if key in D.waves else D.waves.get('mix')
    # wide: oscilloscope + vectorscope; narrow (the Studio's side column): the vectorscope alone
    split = G.w * 0.6 if G.w > 420 * ui else 0.0
    if split > 0:
        # oscilloscope: 40 ms, trigger on a rising zero crossing
        l, r, b, t = 10 * ui, split - 10 * ui, 16 * ui, G.h - 22 * ui
        G.rect(l, b, r, t, (0.05, 0.052, 0.058, 1.0))
        grid = []
        for k in range(1, 8):
            x = l + (r - l) * k / 8
            grid += [(x, b), (x, t)]
        for k in range(1, 4):
            y = b + (t - b) * k / 4
            grid += [(l, y), (r, y)]
        G.segs(grid, (1, 1, 1, 0.06))
        if wv is not None:
            sr = D.wave_sr
            i1 = int(now * sr)
            n = int(0.04 * sr)
            i0 = i1 - n - int(0.02 * sr)
            if i0 > 0 and i1 < len(wv):
                seg = wv[i0:i1]
                zc = np.where((seg[:-1] <= 0) & (seg[1:] > 0))[0]
                s0 = int(zc[0]) if len(zc) else 0
                seg = seg[s0:s0 + n]
                if len(seg) > 2:
                    mid, amp = (b + t) / 2, (t - b) / 2 * 0.85
                    pts = [(l + (r - l) * k / (len(seg) - 1), mid + float(np.clip(v_, -1.2, 1.2)) * amp)
                           for k, v_ in enumerate(seg)]
                    G.strip(pts, acc + (0.35,), width=4.0)
                    G.strip(pts, hot + (1.0,), width=1.6)
        G.text(l, G.h - 16 * ui, 'Oscilloscope: %s (40 ms)' % (key.title()), 10, DIM)
    # vectorscope (mid up, side across) from the stereo mix
    L_, R_ = D.waves.get('mix_l'), D.waves.get('mix_r')
    cx, cy = split + (G.w - split) / 2, (G.h - 10 * ui) / 2 + 8 * ui
    rad = min(G.w - split, G.h - 50 * ui) / 2 - 8 * ui
    circ = []
    for k in range(64):
        a0, a1 = 2 * math.pi * k / 64, 2 * math.pi * (k + 1) / 64
        circ += [(cx + rad * math.cos(a0), cy + rad * math.sin(a0)), (cx + rad * math.cos(a1), cy + rad * math.sin(a1))]
    G.segs(circ, (1, 1, 1, 0.12))
    G.segs([(cx - rad, cy), (cx + rad, cy), (cx, cy - rad), (cx, cy + rad),
            (cx - rad * 0.707, cy - rad * 0.707), (cx + rad * 0.707, cy + rad * 0.707),
            (cx - rad * 0.707, cy + rad * 0.707), (cx + rad * 0.707, cy - rad * 0.707)], (1, 1, 1, 0.07))
    G.text(cx, cy + rad + 4 * ui, 'M', 9, DIM, align='CENTER')
    G.text(cx - rad - 8 * ui, cy - 4 * ui, 'L', 9, DIM, align='CENTER')
    G.text(cx + rad + 8 * ui, cy - 4 * ui, 'R', 9, DIM, align='CENTER')
    if L_ is not None and R_ is not None:
        sr = D.wave_sr
        i1 = int(now * sr)
        i0 = i1 - int(0.06 * sr)
        if i0 > 0 and i1 < len(L_):
            l_, r_ = L_[i0:i1], R_[i0:i1]
            side, mid = (r_ - l_) * 0.7071, (l_ + r_) * 0.7071
            pts = [(cx + float(np.clip(s, -1.4, 1.4)) * rad * 0.7, cy + float(np.clip(m, -1.4, 1.4)) * rad * 0.7)
                   for s, m in zip(side, mid)]
            G.strip(pts, acc + (0.5,), width=1.2)
            num = float((l_ * r_).sum())
            den = math.sqrt(float((l_ * l_).sum() * (r_ * r_).sum())) + 1e-9
            corr = num / den
            y = 10 * ui
            G.rect(cx - rad, y, cx + rad, y + 6 * ui, (0.05, 0.05, 0.06, 1.0))
            x = cx + corr * rad
            G.rect(min(cx, x), y, max(cx, x), y + 6 * ui, (0.35, 0.85, 0.45, 1.0) if corr >= 0 else hot + (1.0,))
            G.text(cx + rad, y + 9 * ui, 'corr %+.2f' % corr, 8, DIM, align='RIGHT')


def _section_at(D, t):
    for s in D.sections:
        if s['start'] <= t < s['end']:
            return s
    return None


def _chord_at(D, t):
    for c in D.chords:
        if c['start'] <= t < c['end']:
            return c['chord']
    return ''


def _lcd_values(D, scene):
    now = _now(scene, D)
    f = min(max(int(now * D.fps), 0), D.n - 1)
    from . import transport
    bar, bt, sixteenth, _ = transport.position(scene)
    t = max(0.0, now)
    k = D.info.get('key', {})
    sec = _section_at(D, now)
    ch = _chord_at(D, now)
    tempo = ('%.2f' % D.bpm).rstrip('0').rstrip('.')
    if (D.info.get('beats') or {}).get('mode') == 'MAP':      # a tempo map: the tempo and signature playing
        tempo = '%s  %s' % (transport.fmt_bpm(scene, None, now), transport.signature(scene, now))
    rows = [('TEMPO', tempo),
            ('KEY', ('%s  %s' % (k.get('name', '?'), k.get('camelot', ''))).strip()),
            ('CHORD', ch if ch and ch != 'N' else '-'),
            ('SECTION', (sec['label'].upper() if sec['label'] == 'Drop' else sec['label']) if sec else '-')]
    hot_sec = bool(sec and sec['label'] in ('Drop', 'Main'))
    return '%4d . %d . %d' % (bar, bt, sixteenth), '%d:%05.2f' % (int(t // 60), t % 60), bt, rows, hot_sec


def _lamps(scene, D):
    """How many beat lamps: the beats in the bar playing (a tempo map's 7/8 bar: 7), at most 12."""
    try:
        from . import transport
        return max(1, min(12, transport.bar_beats(scene, int(math.floor(transport.bar_position(scene) + 1e-9)))))
    except Exception:
        return min(D.bpb, 8)


LCD_TEXT = (0.78, 0.95, 1.0, 1.0)
LCD_BG = (0.06, 0.075, 0.08, 1.0)
LAMP_OFF = (0.12, 0.16, 0.17, 1.0)


def _draw_lcd(G, D, tree, scene, area_key):
    """Logic's LCD: bar.beat.division, time, tempo, key, chord, section, beat lamps.

    A wide, short area (the Studio's top strip) gets one row of read-outs; a taller one stacks them."""
    ui = G.ui
    acc, hot = _accent()
    LAYOUT[area_key] = ('NONE',)
    G.rect(0, 0, G.w, G.h, BG)
    m = 5 * ui
    G.rect(m, m, G.w - m, G.h - m, LCD_BG)
    pos, clock, bt, rows, hot_sec = _lcd_values(D, scene)
    ld = D.info.get('loudness', {})
    info = '%.1f LUFS  ·  LRA %.1f' % (ld.get('integrated', 0.0), ld.get('lra', 0.0))
    if G.w > 4.5 * G.h:
        # one row: values on top, small labels underneath (like Logic's control bar)
        yl = m + 6 * ui
        yv = yl + 14 * ui
        big = max(12.0, min(48.0, (G.h - yv - m - 5 * ui) / ui / 0.74))
        nl = _lamps(scene, D)
        lamps_w = nl * 20 * ui + 16 * ui
        right = G.w - m - lamps_w - 10 * ui
        x = 16 * ui
        w = G.text(x, yv, pos, big, LCD_TEXT)
        G.text(x, yl, 'BAR    BEAT    DIV', 8, DIM)
        x += w + 24 * ui
        if x < right:
            w = G.text(x, yv, clock, big * 0.62, LCD_TEXT)
            G.text(x, yl, 'TIME', 8, DIM)
            x += w + 18 * ui
        sz = max(10.0, big * 0.5)
        for lab, val in rows:
            G.rect(x, yl, x + 1 * ui, G.h - m - 6 * ui, (0.16, 0.2, 0.22, 1.0))
            x += 14 * ui
            if x + 40 * ui > right:
                break
            col = hot + (1.0,) if lab == 'SECTION' and hot_sec else LCD_TEXT
            w = G.text(x, yv, val, sz, col)
            G.text(x, yl, lab, 8, DIM)
            x += max(w, 44 * ui) + 14 * ui
        lx = G.w - m - lamps_w
        lamp_y = yv + 2 * ui
        for i in range(nl):
            on = (i + 1) == bt
            G.rect(lx + i * 20 * ui, lamp_y, lx + i * 20 * ui + 14 * ui, lamp_y + 9 * ui,
                   (hot + (1.0,)) if on and i == 0 else (LCD_TEXT if on else LAMP_OFF))
        G.text(G.w - m - 10 * ui, yl, info, 8, DIM, align='RIGHT')
        return
    big = max(14.0, min(60.0, G.h / ui * 0.36))
    x = 18 * ui
    y = G.h - m - big * ui - 8 * ui
    w = G.text(x, y, pos, big, LCD_TEXT)
    G.text(x + w + 26 * ui, y, clock, big * 0.62, LCD_TEXT)
    G.text(x, y - 13 * ui, 'BAR    BEAT   DIV', 9, DIM)
    G.text(x + w + 26 * ui, y - 13 * ui, 'TIME', 9, DIM)
    cx = x
    cy = max(m + 22 * ui, y - 50 * ui - big * 0.3 * ui)
    sz = max(11.0, big * 0.36)
    for lab, val in rows:
        G.text(cx, cy + sz * ui + 4 * ui, lab, 8, DIM)
        col = hot + (1.0,) if lab == 'SECTION' and hot_sec else LCD_TEXT
        ww = G.text(cx, cy, val, sz, col)
        cx += max(ww, 60 * ui) + 26 * ui
    nl = _lamps(scene, D)
    lx = G.w - m - nl * 22 * ui - 10 * ui
    for i in range(nl):
        on = (i + 1) == bt
        G.rect(lx + i * 22 * ui, G.h - m - 20 * ui, lx + i * 22 * ui + 16 * ui, G.h - m - 10 * ui,
               (hot + (1.0,)) if on and i == 0 else (LCD_TEXT if on else LAMP_OFF))
    G.text(G.w - m - 10 * ui, m + 8 * ui, '%s  ·  %s' % (info, D.info.get('name', '')), 9, DIM, align='RIGHT')


def _draw_overview(G, D, tree, scene, area_key):
    ui = G.ui
    acc, hot = _accent()
    now = _now(scene, D)
    G.rect(0, 0, G.w, G.h, BG)
    l, r, b, t = 10 * ui, G.w - 10 * ui, 22 * ui, G.h - 10 * ui
    LAYOUT[area_key] = ('TIME', l, r, 0.0, D.dur)
    for s in D.sections:
        x0 = l + s['start'] / D.dur * (r - l)
        x1 = l + s['end'] / D.dur * (r - l)
        c = SECTION_COLORS.get(s['label'], (0.4, 0.4, 0.45))
        G.rect(x0, 4 * ui, x1 - 1, 18 * ui, c + (0.85,))
        if x1 - x0 > 40 * ui:
            G.text(x0 + 4 * ui, 7 * ui, s['label'].upper() if s['label'] == 'Drop' else s['label'], 9, (1, 1, 1, 0.95))
    px = int(r - l)
    ev = _envelope(D, 'mix', 0.0, D.dur, px)
    if ev is not None:
        mins, maxs = ev
        mid, amp = (b + t) / 2, (t - b) / 2 * 0.95
        pts = []
        cut = int(px * now / D.dur) if D.dur > 0 else 0
        for i in range(px):
            x = l + i + 0.5
            pts.append(((x, mid + float(mins[i]) * amp), (x, mid + float(maxs[i]) * amp), i < cut))
        G.segs([p for a, bb, played in pts if played for p in (a, bb)], acc + (0.95,))
        G.segs([p for a, bb, played in pts if not played for p in (a, bb)], (0.55, 0.58, 0.62, 0.9))
    x = l + now / max(D.dur, 1e-6) * (r - l)
    G.segs([(x, 0), (x, G.h)], (1, 1, 1, 0.95), width=1.5)


VIEWS = {'SPECTRUM': _draw_spectrum, 'SPECTROGRAM': _draw_spectrogram, 'SCOPE': _draw_scope, 'LCD': _draw_lcd,
         'OVERVIEW': _draw_overview}


def view_fn(mode):
    from . import logicui
    if mode == 'MIXER':
        return logicui.draw_mixer
    if mode == 'SHOTS':
        from . import shotlib
        return shotlib.draw
    if mode == 'CONTROL':
        return logicui.draw_control
    return VIEWS.get(mode, logicui.draw_tracks)


def _ui_scale(ctx):
    return getattr(ctx.preferences.system, 'ui_scale', 0.0) or ctx.preferences.view.ui_scale


_ERRS = set()


def draw_callback():
    ctx = bpy.context
    sp = ctx.space_data
    if getattr(sp, 'tree_type', '') != TREE:
        return
    region = ctx.region
    if region is None:
        return
    G = Draw(region, _ui_scale(ctx))
    gpu.state.blend_set('ALPHA')
    try:
        tree = sp.node_tree
        D = song_data(ctx.scene)
        if D is None and not (tree is not None and tree.mx_mode == 'SHOTS'):
            G.rect(0, 0, G.w, G.h, BG)
            G.text(G.w / 2, G.h / 2, 'Drop a song on Mixxer to see it here', 13, DIM, align='CENTER', vcenter=True)
            return
        mode = tree.mx_mode if tree is not None else 'TRACKS'
        view_fn(mode)(G, D, tree, ctx.scene, ctx.area.as_pointer())
    except Exception as e:
        G.text(10, 10, 'Audio Scope: %s' % e, 10, (1, 0.4, 0.3, 1))
        msg = '%s: %r' % (getattr(sp.node_tree, 'mx_mode', '?'), e)
        if msg not in _ERRS:
            _ERRS.add(msg)
            import traceback
            print('Mixxer Audio Scope draw error', msg)
            traceback.print_exc()
    finally:
        gpu.state.blend_set('NONE')


# ------------------------------------------------------------------------------------ header
_ORIG_HEADER = None


def header_draw(self, context):
    sp = context.space_data
    if getattr(sp, 'tree_type', '') != TREE:
        return _ORIG_HEADER(self, context)
    L = self.layout
    L.template_header()
    tree = sp.node_tree
    if tree is None:
        L.operator('mixxer.scope_new', text='Show Scope', icon='ADD')
        return
    m = tree.mx_mode
    if m == 'CONTROL':
        L.prop(tree, 'mx_mode', text='')
        return
    narrow = context.region.width < 1100 * _ui_scale(context)
    row = L.row(align=True)
    row.prop(tree, 'mx_mode', expand=True, icon_only=narrow)
    L.separator()
    if m in ('TRACKS', 'SPECTROGRAM'):
        L.prop(tree, 'mx_zoom', text='')
        L.prop(tree, 'mx_follow', toggle=True, icon='TRACKING')
    if m == 'TRACKS':
        r = L.row(align=True)
        r.prop(tree, 'mx_hits', toggle=True)
        r.prop(tree, 'mx_curves', toggle=True)
        r.prop(tree, 'mx_norm', toggle=True)
    if m in ('SPECTRUM', 'SPECTROGRAM', 'SCOPE'):
        L.prop(tree, 'mx_source', text='')
    if m == 'SPECTRUM':
        L.prop(tree, 'mx_overlay', toggle=True)
    if m == 'SHOTS':
        sui = getattr(context.window_manager, 'mixxer_shot_ui', None)
        if sui is not None:
            r = L.row(align=True)
            r.prop(sui, 'search', text='', icon='VIEWZOOM')
            r.prop(sui, 'play', text='', icon='PAUSE' if sui.play else 'PLAY')
    L.separator_spacer()
    playing = context.screen.is_animation_playing if context.screen else False
    r = L.row(align=True)
    r.operator('mixxer.play', text='', icon='REW').from_start = True
    r.operator('mixxer.play', text='', icon='PAUSE' if playing else 'PLAY')


# ------------------------------------------------------------------------------------ operators
class MIXXER_OT_scope_new(bpy.types.Operator):
    """Show the Audio Scope here"""
    bl_idname = 'mixxer.scope_new'
    bl_label = 'New Audio Scope'

    mode: EnumProperty(items=[(m[0], m[1], m[2]) for m in MODES], default='TRACKS')

    def execute(self, context):
        t = bpy.data.node_groups.new('Audio Scope', TREE)
        t.mx_mode = self.mode
        t.use_fake_user = True
        if getattr(context.space_data, 'tree_type', '') == TREE:
            context.space_data.node_tree = t
        return {'FINISHED'}


def _window_tree(mode):
    """A scope tree for a new window: reuse one that no editor shows, else make one."""
    shown = set()
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
            if t is not None:
                shown.add(t.name)
    for t in bpy.data.node_groups:
        if t.bl_idname == TREE and t.name.startswith('Scope Window') and t.name not in shown:
            t.mx_mode = mode
            return t
    t = bpy.data.node_groups.new('Scope Window', TREE)
    t.mx_mode = mode
    t.use_fake_user = True
    return t


class MIXXER_OT_scope_window(bpy.types.Operator):
    """Open a 2D audio view in its own window (any area can show one too: Editor Type > Audio Scope)"""
    bl_idname = 'mixxer.scope_window'
    bl_label = 'Open Audio View'

    mode: EnumProperty(name='View', items=[(m[0], m[1], m[2]) for m in MODES], default='TRACKS')

    @classmethod
    def description(cls, context, props):
        d = next((m[2] for m in MODES if m[0] == props.mode), '')
        return '%s. Opens in its own window' % d

    def invoke(self, context, event):
        return self.execute(context)

    def execute(self, context):
        wm = context.window_manager
        win = context.window
        if win is None:
            return {'CANCELLED'}
        # the new window copies an area's size: use the biggest one on screen
        src = max(win.screen.areas, key=lambda a: a.width * a.height)
        before = {w.as_pointer() for w in wm.windows}
        try:
            with context.temp_override(window=win, area=src, region=next(
                    (r for r in src.regions if r.type == 'WINDOW'), None)):
                bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
        except Exception as e:
            self.report({'ERROR'}, 'Could not open a window: %s' % e)
            return {'CANCELLED'}
        new = [w for w in wm.windows if w.as_pointer() not in before]
        if not new:
            self.report({'ERROR'}, 'Could not open a window')
            return {'CANCELLED'}
        a = new[0].screen.areas[0]
        a.type = 'NODE_EDITOR'
        a.ui_type = TREE
        sp = a.spaces.active
        sp.node_tree = _window_tree(self.mode)
        sp.show_region_toolbar = False
        sp.show_region_ui = False
        try:
            sp.overlay.show_context_path = False
        except Exception:
            pass
        return {'FINISHED'}


def _time_at(area, x):
    lay = LAYOUT.get(area.as_pointer())
    if not lay or lay[0] != 'TIME':
        return None
    _, x0, x1, t0, t1 = lay
    if x < x0 - 2:
        return None
    return t0 + (min(max(x, x0), x1) - x0) / max(x1 - x0, 1) * (t1 - t0)


def _scope_poll(context):
    sp = context.space_data
    return getattr(sp, 'tree_type', '') == TREE and context.area is not None and context.region is not None and \
        context.region.type == 'WINDOW'


INTERACTIVE = ('TRACKS', 'MIXER', 'CONTROL', 'SHOTS')
DEBUG = {'events': None}     # tests: a list here collects the click operator's events


def _mode(context):
    t = getattr(context.space_data, 'node_tree', None)
    return t.mx_mode if t is not None else 'TRACKS'


class MIXXER_OT_scope_click(bpy.types.Operator):
    """Click or drag a control in the Studio views (faders, knobs, buttons, ruler, sections); elsewhere move the
    playhead"""
    bl_idname = 'mixxer.scope_click'
    bl_label = 'Audio Scope Click'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _scope_poll(context)

    def _seek(self, context, event):
        t = _time_at(context.area, event.mouse_region_x)
        D = song_data(context.scene)
        if t is None or D is None:
            return False
        context.scene.frame_set(int(math.floor(D.start + t * D.fps)), subframe=0.0)
        return True

    def invoke(self, context, event):
        from . import logicui
        self.area_key = context.area.as_pointer()
        self.state = None
        mode = _mode(context)
        if mode in INTERACTIVE:
            z = logicui.hit(self.area_key, event.mouse_region_x, event.mouse_region_y)
            if DEBUG['events'] is not None:
                DEBUG['events'].append(('invoke', mode, z and z.kind, event.type, event.value, round(time.time(), 3)))
            if z is None:
                return {'PASS_THROUGH'}
            if z.kind in logicui.MENU_KINDS:
                # the menu opens when the button comes up: opened on the press, Blender takes the release as a
                # pick of the menu item that lands under the mouse
                self.state = {'kind': 'menu_click', 'z': z}
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}
            try:
                self.state = logicui.press(context, event, self.area_key, z)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.report({'WARNING'}, 'Mixxer: %s' % e)
                return {'CANCELLED'}
            if self.state is None:
                self.state = {'kind': 'hold'}     # swallow the drag so the node editor doesn't box-select
        else:
            if not self._seek(context, event):
                return {'PASS_THROUGH'}
            self.state = {'kind': 'seek_plain'}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        from . import logicui
        k = self.state.get('kind')
        if DEBUG['events'] is not None:
            DEBUG['events'].append(('modal', k, event.type, event.value, round(time.time(), 3)))
        if event.type == 'MOUSEMOVE':
            if k == 'seek_plain':
                self._seek(context, event)
            elif k not in ('hold', 'menu_click'):
                try:
                    logicui.drag(context, event, self.area_key, self.state)
                except Exception as e:
                    print('Mixxer scope drag:', e)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if k == 'menu_click':
                try:
                    logicui.press(context, event, self.area_key, self.state['z'])
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    self.report({'WARNING'}, 'Mixxer: %s' % e)
                return {'FINISHED'}
            if k not in ('hold', 'seek_plain'):
                try:
                    logicui.release(context, event, self.area_key, self.state)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    self.report({'WARNING'}, 'Mixxer: %s' % e)
                if k in logicui.LT_DRAGS:           # the light tracks: hover where the mouse is now, not where it began
                    try:
                        x, y = event.mouse_region_x, event.mouse_region_y
                        logicui.HOVER_XY[self.area_key] = (x, y)
                        logicui.HOVER_Z[self.area_key] = logicui.hit(self.area_key, x, y)
                    except Exception:
                        pass
            return {'FINISHED'}
        if event.type in ('ESC', 'RIGHTMOUSE') and event.value == 'PRESS':
            if k not in ('hold', 'seek_plain', 'menu_click'):
                logicui.release(context, event, self.area_key, self.state, cancel=True)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


class MIXXER_OT_scope_double(bpy.types.Operator):
    """Double-click a control: a fader or knob back to its default, the tempo or a bar to type, a section to
    rename"""
    bl_idname = 'mixxer.scope_double'
    bl_label = 'Audio Scope Double-click'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _scope_poll(context) and _mode(context) in INTERACTIVE

    def invoke(self, context, event):
        from . import logicui
        ak = context.area.as_pointer()
        z = logicui.hit(ak, event.mouse_region_x, event.mouse_region_y)
        if z is None:
            return {'PASS_THROUGH'}
        try:
            if logicui.double(context, event, ak, z):
                return {'FINISHED'}
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.report({'WARNING'}, 'Mixxer: %s' % e)
            return {'CANCELLED'}
        return {'PASS_THROUGH'}       # Blender then sends it again as a plain click


class MIXXER_OT_scope_menu(bpy.types.Operator):
    """Right-click: the menu for the control under the mouse, or the view's own menu"""
    bl_idname = 'mixxer.scope_menu'
    bl_label = 'Audio Scope Menu'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _scope_poll(context)

    def invoke(self, context, event):
        from . import logicui
        ak = context.area.as_pointer()
        z = logicui.hit(ak, event.mouse_region_x, event.mouse_region_y) if _mode(context) in INTERACTIVE else None
        if DEBUG['events'] is not None:
            DEBUG['events'].append(('menu_op', _mode(context), z and z.kind, event.type, event.value, round(time.time(), 3)))
        if z is not None and logicui.context_menu(context, event, ak, z):
            return {'FINISHED'}
        bpy.ops.wm.call_menu(name='MIXXER_MT_scope_view')
        return {'FINISHED'}


class MIXXER_OT_scope_hover(bpy.types.Operator):
    """Highlight the control under the mouse (and describe it in Quick Help)"""
    bl_idname = 'mixxer.scope_hover'
    bl_label = 'Audio Scope Hover'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _scope_poll(context) and _mode(context) in INTERACTIVE

    def invoke(self, context, event):
        from . import logicui
        ak = context.area.as_pointer()
        z = logicui.hit(ak, event.mouse_region_x, event.mouse_region_y)
        if DEBUG['events'] is not None:
            DEBUG['events'].append(('hover', _mode(context), z and z.kind, event.type, event.value, round(time.time(), 3)))
        key = z.key() if z is not None else None
        logicui.HOVER_Z[ak] = z
        logicui.HOVER_XY[ak] = (event.mouse_region_x, event.mouse_region_y)
        try:                                   # the Camera track plays a camera's preview under the mouse
            from . import camstrip
            camstrip.hover(ak, z.d.get('uid', -1) if z is not None and z.kind in camstrip.CAM_KINDS else -1)
        except Exception:
            pass
        others = [k for k in logicui.HOVER if k != ak and logicui.HOVER[k] is not None]
        if z is not None and z.kind in ('cam_gap', 'cam_gap_add', 'lt_gap', 'lt_gap_add'):     # a line's + follows it
            context.area.tag_redraw()
        if logicui.HOVER.get(ak) != key or others:
            for k in others:
                logicui.HOVER[k] = None
                logicui.HOVER_Z[k] = None
            logicui.HOVER[ak] = key
            mode = _mode(context)
            logicui.HOVER_MODE[ak] = mode
            if others or mode == 'CONTROL':
                tag_scopes()
            else:
                context.area.tag_redraw()
        return {'PASS_THROUGH'}


class MIXXER_OT_scope_wheel(bpy.types.Operator):
    """Mouse wheel, like Logic: over a knob or fader it nudges it; in Tracks it scrolls the tracks (Shift: along
    the song), Control-Option / Command / Option + wheel zooms at the pointer; in the Mixer it scrolls the strips"""
    bl_idname = 'mixxer.scope_wheel'
    bl_label = 'Audio Scope Wheel'
    bl_options = {'INTERNAL'}
    delta: bpy.props.IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        return _scope_poll(context)

    def invoke(self, context, event):
        from . import logicui
        ak = context.area.as_pointer()
        mode = _mode(context)
        zoomkey = event.ctrl or event.alt or event.oskey
        if mode in INTERACTIVE and not zoomkey:
            z = logicui.hit(ak, event.mouse_region_x, event.mouse_region_y)
            if z is not None and z.kind in ('send', 'react', 'fader', 'vol_value', 'hvol', 'click_vol', 'pw_knob',
                                            'pw_eqband', 'pw_bg', 'pw_title'):
                if logicui.wheel(context, event, ak, z, -self.delta) or z.kind in ('pw_bg', 'pw_title'):
                    return {'FINISHED'}
        t = context.space_data.node_tree
        if t is not None and t.mx_mode == 'SHOTS':
            from . import shotlib
            shotlib.wheel(context, ak, self.delta)
            return {'FINISHED'}
        D = song_data(context.scene)
        if t is None or D is None:
            return {'PASS_THROUGH'}
        ui = context.preferences.system.ui_scale
        if t.mx_mode in ('TRACKS', 'SPECTROGRAM'):
            v = view_state(ak, t, D)
            if zoomkey:
                zoom_view(context, ak, t, D, 1.18 ** self.delta, anchor=_time_at(context.area, event.mouse_region_x))
            elif not event.shift and t.mx_mode == 'TRACKS' and v.get('content_h', 0) > v.get('avail_h', 1e9) + 1:
                pan_view(context, ak, t, D, dy=self.delta * 36 * ui)
            else:
                pan_view(context, ak, t, D, dt=self.delta * 0.08 * v['span'])
            return {'FINISHED'}
        if t.mx_mode == 'MIXER':
            v = VIEW.setdefault(ak, {'mx': 0.0})
            if v.get('strips_w', 0) > v.get('avail_w', 1e9):
                v['mx'] = v.get('mx', 0.0) + self.delta * 60 * ui
                context.area.tag_redraw()
                return {'FINISHED'}
        return {'PASS_THROUGH'}


def scrub(context, D, dt, key=None):
    """Move the playhead by dt seconds (a trackpad swipe), in whole frames: the part of a frame left over waits for
    the next swipe event, so slow swipes move too. Goes through Blender's frame step, so the audio scrubs with it.
    -> the seconds actually moved."""
    sc = context.scene
    v = VIEW.setdefault(key or 'scrub', {})
    f = dt * D.fps + v.get('scrub_res', 0.0)
    df = int(f)
    v['scrub_res'] = f - df
    if not df:
        return 0.0
    cur = sc.frame_current
    lo, hi = (sc.frame_preview_start, sc.frame_preview_end) if sc.use_preview_range else (sc.frame_start,
                                                                                           sc.frame_end)
    lo, hi = min(lo, sc.frame_start), max(hi, sc.frame_end)
    nf = max(lo, min(hi, cur + df))
    if nf == cur:
        return 0.0
    try:
        bpy.ops.screen.frame_offset(delta=nf - cur)
    except Exception:
        sc.frame_set(nf)
    return (sc.frame_current - cur) / D.fps


GESTURE_GAP = 0.3       # s without trackpad events: the next swipe is a new gesture
GESTURE_LOCK = 8.0      # px a swipe goes before it keeps to one direction


def swipe_axes(v, dx, dy, now=None):
    """A swipe keeps the direction it started in: sideways stays sideways (it never drifts through the tracks), up /
    down stays up / down, one that starts diagonally moves freely. The momentum after your fingers lift is the same
    gesture. -> (dx, dy) to use."""
    now = time.perf_counter() if now is None else now
    g = v.get('gesture')
    if g is None or now - g['t'] > GESTURE_GAP:
        g = v['gesture'] = {'t': now, 'ax': 0.0, 'ay': 0.0, 'lock': None}
    g['t'] = now
    if g['lock'] is None:
        g['ax'] += abs(dx)
        g['ay'] += abs(dy)
        if g['ax'] + g['ay'] >= GESTURE_LOCK:
            g['lock'] = 'X' if g['ax'] > 2.0 * g['ay'] else 'Y' if g['ay'] > 2.0 * g['ax'] else 'XY'
        elif abs(dy) < abs(dx):                          # not decided yet: the stronger direction
            return dx, 0
        else:
            return 0, dy
    if g['lock'] == 'X':
        return dx, 0
    if g['lock'] == 'Y':
        return 0, dy
    return dx, dy


def swipe_scrubs(tree, event):
    """Does this swipe scrub the song (else it scrolls the view)? Tracks' setting, Option the other one."""
    scrub_ = tree is not None and getattr(tree, 'mx_swipe', 'SCROLL') == 'SCRUB'
    return scrub_ != bool(event.alt)


class MIXXER_OT_scope_pan(bpy.types.Operator):
    """Two-finger trackpad swipe: scroll the view, sideways along the song and up / down through the tracks (the
    playhead stays where it is). Option-swipe sideways: scrub the song (the playhead and the visuals move with your
    fingers; Tracks' menu can swap the two). Pinch or Command-swipe: zoom at the pointer. Over the Mixer the strips
    scroll when they don't fit; over the other views a swipe scrubs"""
    bl_idname = 'mixxer.scope_pan'
    bl_label = 'Audio Scope Trackpad'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        t = getattr(context.space_data, 'node_tree', None)
        return _scope_poll(context) and t is not None

    def invoke(self, context, event):
        t = context.space_data.node_tree
        ak = context.area.as_pointer()
        dx = event.mouse_prev_x - event.mouse_x          # like Blender's 2D views: the content follows the fingers
        dy = event.mouse_prev_y - event.mouse_y
        mode = t.mx_mode
        if mode == 'SHOTS':                              # the library scrolls up and down
            if event.type != 'TRACKPADZOOM':
                from . import shotlib
                v = VIEW.setdefault(ak, {})
                _dx, dy2 = swipe_axes(v, dx, dy)
                shotlib.pan(context, ak, -dy2)
            return {'FINISHED'}
        D = song_data(context.scene)
        if D is None:
            return {'PASS_THROUGH'}
        if event.type == 'TRACKPADZOOM':
            if mode not in ('TRACKS', 'SPECTROGRAM'):
                return {'PASS_THROUGH'}
            zoom_view(context, ak, t, D, max(0.25, 1.0 + 0.01 * dx), anchor=_time_at(context.area,
                                                                                         event.mouse_region_x))
            return {'FINISHED'}
        if mode == 'MIXER':
            v = VIEW.setdefault(ak, {'mx': 0.0})
            dx, dy = swipe_axes(v, dx, dy)
            if dx and (v.get('strips_w', 0) > v.get('avail_w', 1e9) or event.shift):
                v['mx'] = v.get('mx', 0.0) + dx
                context.area.tag_redraw()
            return {'FINISHED'}
        if mode in ('TRACKS', 'SPECTROGRAM'):
            lay = LAYOUT.get(ak)
            width = (lay[2] - lay[1]) if lay and lay[0] == 'TIME' else max(context.region.width, 1)
            v = view_state(ak, t, D)
            if event.ctrl or event.oskey:                # Command-scroll on a trackpad zooms too
                zoom_view(context, ak, t, D, max(0.25, 1.0 + 0.01 * dy), anchor=_time_at(context.area,
                                                                                            event.mouse_region_x))
                return {'FINISHED'}
            dx, dy = swipe_axes(v, dx, dy)
            dt = dx * v['span'] / max(width, 1)
            vy = -dy if mode == 'TRACKS' else 0.0
            if dx and swipe_scrubs(t, event) and not event.shift:
                moved = scrub(context, D, dt, ak)        # the view moves with the playhead: it stays put on screen
                follow = t.mx_follow
                pan_view(context, ak, t, D, dt=moved, dy=vy)
                if moved and is_playing() and follow:    # a scrub while playing keeps Catch on
                    t.mx_follow = True
                return {'FINISHED'}
            if dt or vy:
                pan_view(context, ak, t, D, dt=dt, dy=vy)
            return {'FINISHED'}
        # the other views (Spectrum, Scope, LCD, Overview, control bar): a swipe scrubs, about 8 bars per width
        if not dx:
            return {'PASS_THROUGH'}
        b = (bake.song_cached(context.scene) or {}).get("beats", {})
        bar = 4 * 60.0 / float(b.get('bpm', 120.0) or 120.0)
        scrub(context, D, dx * 8 * bar / max(context.region.width, 1), ak)
        context.area.tag_redraw()
        return {'FINISHED'}


class MIXXER_OT_scope_view_key(bpy.types.Operator):
    """Logic's zoom keys over Tracks: Command-Left / Right zoom out / in, Command-Up / Down make the tracks smaller /
    taller, Z the whole song (again: back)"""
    bl_idname = 'mixxer.scope_view_key'
    bl_label = 'Audio Scope Zoom Key'
    bl_options = {'INTERNAL'}
    action: bpy.props.EnumProperty(items=[('OUT', 'Zoom out', ''), ('IN', 'Zoom in', ''), ('V_OUT', 'Smaller tracks', ''),
                                          ('V_IN', 'Taller tracks', ''), ('FIT', 'Zoom to fit', '')])

    @classmethod
    def poll(cls, context):
        t = getattr(context.space_data, 'node_tree', None)
        return _scope_poll(context) and t is not None and t.mx_mode in ('TRACKS', 'SPECTROGRAM') and \
            song_data(context.scene) is not None

    def execute(self, context):
        t = context.space_data.node_tree
        D = song_data(context.scene)
        ak = context.area.as_pointer()
        if self.action == 'FIT':
            zoom_fit(context, ak, t, D)
        elif self.action in ('OUT', 'IN'):
            zoom_view(context, ak, t, D, 1.5 if self.action == 'OUT' else 1 / 1.5)
        else:
            v = view_state(ak, t, D)
            v['vz'] = min(4.0, max(0.5, v.get('vz', 1.0) * (1.25 if self.action == 'V_IN' else 0.8)))
            context.area.tag_redraw()
        return {'FINISHED'}


KEY_ACTIONS = [('START', 'Go to start', ''), ('PREV_BAR', 'Back a bar', ''), ('NEXT_BAR', 'Forward a bar', ''),
               ('PREV_SECTION', 'Previous section', ''), ('NEXT_SECTION', 'Next section', ''),
               ('CLICK', 'Click on / off', ''), ('AUTO', 'Automation write', ''),
               ('GROUP', 'Group camera or light lines', ''),
               ('TAP', 'Tap tempo', ''), ('MUTE', 'Mute track', ''), ('SOLO', 'Solo track', ''),
               ('UP', 'Previous track', ''), ('DOWN', 'Next track', ''), ('CLOSE', 'Close plug-in window', ''),
               ('DELETE', 'Delete the selected region', '')]


class MIXXER_OT_scope_key(bpy.types.Operator):
    """Logic's key commands over the Studio views: Return start, comma / period a bar, K click, M mute,
    S solo, up / down select a track, T tap tempo, A automation write, Delete the selected cameras (or region),
    Command-G group the selected camera or light lines"""
    bl_idname = 'mixxer.scope_key'
    bl_label = 'Audio Scope Key'
    bl_options = {'INTERNAL'}
    action: bpy.props.EnumProperty(items=KEY_ACTIONS)

    @classmethod
    def poll(cls, context):
        return _scope_poll(context) and song_data(context.scene) is not None

    def execute(self, context):
        from . import logicui
        return {'FINISHED'} if logicui.key_command(context, self.action) else {'PASS_THROUGH'}


class MIXXER_OT_scope_zoom(bpy.types.Operator):
    """Zoom the Tracks / Spectrogram view in or out"""
    bl_idname = 'mixxer.scope_zoom'
    bl_label = 'Scope Zoom'
    delta: bpy.props.IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        sp = context.space_data
        return getattr(sp, 'tree_type', '') == TREE and sp.node_tree is not None and \
            sp.node_tree.mx_mode in ('TRACKS', 'SPECTROGRAM')

    def execute(self, context):
        t = context.space_data.node_tree
        keys = [z[0] for z in ZOOMS]
        i = keys.index(t.mx_zoom)
        t.mx_zoom = keys[max(0, min(len(keys) - 1, i + self.delta))]
        return {'FINISHED'}


# ------------------------------------------------------------------------------------ redraw + setup
def tag_scopes():
    wm = bpy.context.window_manager
    if wm is None:
        return
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'NODE_EDITOR' and getattr(a.spaces.active, 'tree_type', '') == TREE:
                a.tag_redraw()


@bpy.app.handlers.persistent
def _on_frame(scene, *args):
    from .output import rendering
    if rendering():                 # Blender renders frame by frame: no UI work from the render's frame changes
        return
    tag_scopes()


@bpy.app.handlers.persistent
def _on_load(*args):
    invalidate()


def ensure_tree(name='Audio Scope', mode='TRACKS'):
    t = bpy.data.node_groups.get(name)
    if t is None or t.bl_idname != TREE:
        t = bpy.data.node_groups.new(name, TREE)
        t.mx_mode = mode
        t.use_fake_user = True
    return t


def fix_spaces():
    """Every Audio Scope area gets a scope tree; the node editor's own sidebar and toolbar stay hidden."""
    wm = bpy.context.window_manager
    if wm is None:
        return
    for w in wm.windows:
        if w.workspace is not None and w.workspace.name.startswith('Studio'):
            trees = [a.spaces.active.node_tree for a in w.screen.areas if a.type == 'NODE_EDITOR' and
                     getattr(a.spaces.active, 'tree_type', '') == TREE]
            if None in trees or sum(1 for t in trees if t is not None and t.name == 'Audio Scope') > 1:
                from . import workspace          # a Studio appended into a file: its views by their places
                try:
                    workspace.assign_scopes(w)
                except Exception as e:
                    print('Mixxer Studio views:', e)
        for a in w.screen.areas:
            if a.type != 'NODE_EDITOR':
                continue
            sp = a.spaces.active
            if getattr(sp, 'tree_type', '') != TREE:
                continue
            if sp.node_tree is None:
                sp.node_tree = ensure_tree()
            if sp.show_region_toolbar:
                sp.show_region_toolbar = False
            try:
                if sp.overlay.show_context_path:
                    sp.overlay.show_context_path = False
            except Exception:
                pass


_HANDLES = []
_KM = []
OPS = [MIXXER_OT_scope_new, MIXXER_OT_scope_click, MIXXER_OT_scope_double, MIXXER_OT_scope_menu,
       MIXXER_OT_scope_hover, MIXXER_OT_scope_wheel, MIXXER_OT_scope_pan, MIXXER_OT_scope_view_key,
       MIXXER_OT_scope_key, MIXXER_OT_scope_zoom, MIXXER_OT_scope_window]


def register():
    global _ORIG_HEADER
    bpy.utils.register_class(MixxerScopeTree)
    for c in OPS:
        bpy.utils.register_class(c)
    from . import logicui
    logicui.register()
    _HANDLES.append(bpy.types.SpaceNodeEditor.draw_handler_add(draw_callback, (), 'WINDOW', 'POST_PIXEL'))
    if _ORIG_HEADER is None:
        _ORIG_HEADER = bpy.types.NODE_HT_header.draw
        bpy.types.NODE_HT_header.draw = header_draw
    if _on_frame not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_on_frame)
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)
    kc = bpy.context.window_manager.keyconfigs.addon if bpy.context.window_manager else None
    if kc is not None:
        # 'View2D' is the first keymap a node editor's main region checks (before 'Frames', which takes the arrow
        # keys, and before 'Node Editor'); every item polls for an Audio Scope, so other editors are untouched
        km = kc.keymaps.new(name='View2D', space_type='EMPTY', region_type='WINDOW')
        # any modifier: Option-drag copies a region, Option-click solos just one track, Control drags freely
        _KM.append((km, km.keymap_items.new('mixxer.scope_click', 'LEFTMOUSE', 'PRESS', any=True)))
        _KM.append((km, km.keymap_items.new('mixxer.scope_double', 'LEFTMOUSE', 'DOUBLE_CLICK')))
        _KM.append((km, km.keymap_items.new('mixxer.scope_menu', 'RIGHTMOUSE', 'PRESS')))
        _KM.append((km, km.keymap_items.new('mixxer.scope_hover', 'MOUSEMOVE', 'ANY')))
        for ev, d in (('WHEELDOWNMOUSE', 1), ('WHEELUPMOUSE', -1)):
            for mods in ({}, {'shift': True}, {'ctrl': True}, {'alt': True}, {'oskey': True},
                         {'ctrl': True, 'alt': True}):
                k = km.keymap_items.new('mixxer.scope_wheel', ev, 'PRESS', **mods)
                k.properties.delta = d
                _KM.append((km, k))
        for ev in ('TRACKPADPAN', 'TRACKPADZOOM'):
            for mods in ({}, {'ctrl': True}, {'oskey': True}, {'shift': True}, {'alt': True}):
                _KM.append((km, km.keymap_items.new('mixxer.scope_pan', ev, 'ANY', **mods)))
        for key, action, mods in (('LEFT_ARROW', 'OUT', {'oskey': True}), ('RIGHT_ARROW', 'IN', {'oskey': True}),
                                  ('UP_ARROW', 'V_OUT', {'oskey': True}), ('DOWN_ARROW', 'V_IN', {'oskey': True}),
                                  ('Z', 'FIT', {})):
            k = km.keymap_items.new('mixxer.scope_view_key', key, 'PRESS', **mods)
            k.properties.action = action
            _KM.append((km, k))
        for key, action, kw in (('RET', 'START', {}), ('HOME', 'START', {}), ('COMMA', 'PREV_BAR', {}),
                                ('PERIOD', 'NEXT_BAR', {}), ('COMMA', 'PREV_SECTION', {'shift': True}),
                                ('PERIOD', 'NEXT_SECTION', {'shift': True}),
                                ('K', 'CLICK', {}), ('A', 'AUTO', {}), ('T', 'TAP', {}), ('M', 'MUTE', {}),
                                ('S', 'SOLO', {}), ('UP_ARROW', 'UP', {}), ('DOWN_ARROW', 'DOWN', {}),
                                ('ESC', 'CLOSE', {}), ('DEL', 'DELETE', {}), ('BACK_SPACE', 'DELETE', {}),
                                ('G', 'GROUP', {'oskey': True}), ('G', 'GROUP', {'ctrl': True})):
            k = km.keymap_items.new('mixxer.scope_key', key, 'PRESS', **kw)
            k.properties.action = action
            _KM.append((km, k))


def unregister():
    global _ORIG_HEADER
    for km, kmi in _KM:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _KM.clear()
    for h in _HANDLES:
        bpy.types.SpaceNodeEditor.draw_handler_remove(h, 'WINDOW')
    _HANDLES.clear()
    if _ORIG_HEADER is not None:
        bpy.types.NODE_HT_header.draw = _ORIG_HEADER
        _ORIG_HEADER = None
    for lst, fn in ((bpy.app.handlers.frame_change_post, _on_frame), (bpy.app.handlers.load_post, _on_load)):
        if fn in lst:
            lst.remove(fn)
    try:
        from . import logicui
        logicui.unregister()
    except Exception:
        pass
    for c in reversed(OPS):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    try:
        bpy.utils.unregister_class(MixxerScopeTree)
    except Exception:
        pass
