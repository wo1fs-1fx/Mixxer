"""Visualizer Effects: Ducky 3D's and CGMatter's audio-reactive techniques, as effects you stack on any visualizer.

Each effect is a geometry-nodes modifier added after a visualizer's own (MX Scope, MX Spectrum, MX Orb, MX Comets ...,
or MX Balls): every frame it takes what the visualizer made and moves it, lights it or copies it with the music. The
effects read the baked channels the way every visualizer does (MX_DATA_Chan: kick, snare, hats, bass, energy, the
beat and bar counts ...), so they play, scrub and render exactly with nothing running at render time, and live mode
moves them along with the playhead. Light goes through the attributes every surface reads: mx_glow (multiplied) and
mx_val (raised, so the colour runs to the hot one), which is how a quiet part can still flash.

Ducky 3D ("only a few elements react"; the song pushes a noise through its fourth dimension; keep one motion that
isn't the music; seeds and turns step on the beat):
  Pump a Few      on each hit a random few pieces punch out, grow and flare (his spiky ball: 12 %, the kick mapped
                  0.02-0.45 -> 1.0-2.6, the tips 1 -> 5 times as bright); a new few every beat
  Only a Few Lit  only a share of the pieces glow, more of them the louder it gets (his LED tiles); a new pick a bar
  Twinkle         his network sphere: a random value mixed half and half with a 4D noise, over a threshold the hats
                  lower, the noise drifting on its own
  Bass Warp       a 4D noise warps the shape and the bass moves it through its fourth dimension (his disc stack)
  Beat Spin       a turn that lands on the bars (whole steps, so it loops), nudged by the kick, over a slow spin
CGMatter:
  Pulse Travel    a swell runs along the visualizer on every beat (pulses travelling along the ribbons)
  Sphere Morph    the bass pulls the shape into a ball (his spherize and plane-to-sphere morphs), or bends a long
                  one (a waveform) round into a ring facing the camera
  Zoom Echoes     his infinite zoom: copies a level apart (2 times as big, turned 60 degrees, so a level on it is the
                  same picture), stepping one level per beat
  Echo Twist      his twisting nested cubes: echoes a little bigger, each turning a few frames after the one inside
  Beat Rings      sonar rings (a Compare within a width) run out from the middle on the beat; the kick fattens them
  Draw On         it draws itself on along its length, every bar or with the music (his growing, trimmed curves)
  Hum             the hats shake its pieces too fast to follow, so motion blur smears it (his sin(frame * e * pi))

Sizes are shares of the visualizer's own size (half its bounding box's diagonal), so an effect reads the same on a
small orb and a wide waveform. Pieces are the separate parts of a visualizer (mesh islands, curves); Patches are
Voronoi cells over one surface, for visualizers made of one piece (an orb, a terrain).
"""
import math

from .nodes import NB, Iface, new_tree

FX_VERSION = 1
PREFIX = 'MX FX '
E_PI = math.e * math.pi            # CGMatter's hum: sin(frame * e * pi), a new swing every frame

# key: (label, artist, icon, what it does)
EFFECTS = {
    'PUMP': ('Pump a Few', 'Ducky 3D', 'FORCE_FORCE',
             'On each hit a random few pieces punch out, grow and flare; a new few every beat'),
    'FEWLIT': ('Only a Few Lit', 'Ducky 3D', 'LIGHT_POINT',
               'Only a share of the pieces glow, more of them the louder it gets; a new pick every bar'),
    'TWINKLE': ('Twinkle', 'Ducky 3D', 'LIGHT_SUN',
                'Sparkles drift over it; the hats make more of them'),
    'BASSWARP': ('Bass Warp', 'Ducky 3D', 'MOD_NOISE',
                 'A noise warps the shape; the bass pushes it through its fourth dimension'),
    'SPIN': ('Beat Spin', 'Ducky 3D', 'FILE_REFRESH',
             'Turns a step on every bar, nudged by the kick, over a slow spin of its own'),
    'PULSE': ('Pulse Travel', 'CGMatter', 'IPO_EASE_IN_OUT',
              'A swell runs along it on every beat, glowing; the kick makes it bigger'),
    'SPHERE': ('Sphere Morph', 'CGMatter', 'SPHERE',
               'The bass pulls the shape into a ball, or bends a long one round into a ring'),
    'ZOOM': ('Zoom Echoes', 'CGMatter', 'ZOOM_IN',
             'An endless zoom through copies of itself, a level a beat'),
    'ECHO': ('Echo Twist', 'CGMatter', 'MOD_SCREW',
             'Echoes around it swing after each kick, each a few frames behind'),
    'RINGS': ('Beat Rings', 'CGMatter', 'MESH_CIRCLE',
              'Sonar rings run out from the middle on the beat; the kick fattens them'),
    'DRAW': ('Draw On', 'CGMatter', 'GREASEPENCIL',
             'It draws itself on along its length, every bar or with the music'),
    'HUM': ('Hum', 'CGMatter', 'FORCE_HARMONIC',
            'The hats shake it too fast to follow: motion blur smears it'),
}
GROUPS = [('Ducky 3D', ['PUMP', 'FEWLIT', 'TWINKLE', 'BASSWARP', 'SPIN']),
          ('CGMatter', ['PULSE', 'SPHERE', 'ZOOM', 'ECHO', 'RINGS', 'DRAW', 'HUM'])]
ORDER = [k for _, ks in GROUPS for k in ks]
EVERY = ['Half Beat', 'Beat', '2 Beats', 'Bar', '2 Bars', '4 Bars']


def group_of(key):
    return PREFIX + EFFECTS[key][0]


def key_of_group(name):
    return next((k for k in EFFECTS if group_of(k) == name), None)


# ====================================================================================== shared pieces
class _FX:
    """One effect's group: Geometry in and out, its knobs, the Data panel (set by Mixxer) and the pieces they share:
    the song (a channel, the beat clock), the visualizer's centre and size, its pieces or patches, and its light."""

    def __init__(self, key):
        self.t = new_tree(group_of(key))
        self.nb, self.g = NB(self.t), Iface(self.t)
        self.g.inp('Geometry', 'GEOMETRY')
        self.g.outp('Geometry', 'GEOMETRY')
        self.menus = []
        self._ch = self._clock = self._sel = None
        self.version = FX_VERSION

    # ------------------------------------------------------------------ the knobs
    def menu(self, name, key, default, desc):
        self.g.inp(name, 'MENU', description=desc, key=key)
        self.menus.append((key, default))

    def react(self, default, desc):
        self.menu('React To', 'React', default, desc)

    def every(self, default, name='Every', desc='How often: half a beat, a beat, two beats, a bar (the song\'s own '
                                                  'bars, odd meters too), two or four bars'):
        self.menu(name, 'Every', default, desc)

    def seed(self):
        self.g.inp('Seed', 'INT', 0, 0, 100000, description='Another random take')

    # ------------------------------------------------------------------ after the knobs
    def start(self, extra=()):
        """extra: more inputs Mixxer sets, in the Data panel: (name, kind, key), e.g. a path's data object."""
        from .groups import Ctx, data_inputs
        data_inputs(self.g)
        # the hidden-line curtains' material (set by Mixxer): matte black sheets hanging 30 m below the lines, not
        # part of the shape (left out of its centre and size, never picked, dropped where they would tear)
        self.g.cur_panel = next(i for i in self.t.interface.items_tree if i.item_type == 'PANEL' and
                                i.name.startswith('Data'))
        self.g.inp('Curtain Material', 'MATERIAL', key='CurtainMat')
        for name, kind, key in extra:
            self.g.inp(name, kind, key=key)
        self.g.end_panel()
        nb = self.nb
        self.g.nodes(nb)
        self.C = Ctx(nb, self.g)
        nb.next_col()
        # what the visualizer made, as plain geometry (its attributes come along)
        self.geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': self.g.socket('Geometry')}).outputs[0]
        self.curtain = nb.out(nb.node('GeometryNodeMaterialSelection', {'Material': self.g.socket('CurtainMat')}),
                              'Selection')
        shape = _not(nb, self.curtain)
        st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                     inputs={'Geometry': self.geo, 'Selection': shape, 'Attribute': nb.position()})
        self.ctr = _en(st, 'Mean')                      # its centre: the mean point (steadier than the box's)
        self.bmin, self.bmax = _en(st, 'Min'), _en(st, 'Max')
        self.R = nb.math('MAXIMUM', nb.mul(nb.vmath('LENGTH', nb.vmath('SUBTRACT', self.bmax, self.bmin)), 0.5), 0.01)
        # the shape in its own size: the centre at 0, about -1..1
        self.rel = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.position(), self.ctr), scale=nb.div(1.0, self.R))
        self.beat = self.C.chan_at('ch_beat', self.C.frame)
        self.bar = self.C.chan_at('ch_bar', self.C.frame)
        nb.next_col()

    def react_sel(self):
        """The React To channel's attribute name (one Menu Switch per menu input: built once)."""
        if self._sel is None:
            from .groups import REACT_CHANNELS
            self._sel = self.nb.menu_switch(self.g.socket('React'), REACT_CHANNELS)
        return self._sel

    def ch(self):
        """The React To channel now."""
        if self._ch is None:
            self._ch = self.C.chan_at_s(self.react_sel(), self.C.frame)
        return self._ch

    def clock(self):
        """The Every menu as a running count: +1 a step (the beat and bar channels: a tempo map and odd bars too)."""
        if self._clock is None:
            nb, b, B = self.nb, self.beat, self.bar
            self._clock = nb.menu_switch(self.g.socket('Every'), [
                ('Half Beat', nb.mul(b, 2.0)), ('Beat', b), ('2 Beats', nb.mul(b, 0.5)), ('Bar', B),
                ('2 Bars', nb.mul(B, 0.5)), ('4 Bars', nb.mul(B, 0.25))], data_type='FLOAT')
        return self._clock

    def ease(self, u, k):
        """1 - (1 - u)^k: quick on the step, settling before the next (k = 1: even)."""
        nb = self.nb
        return nb.sub(1.0, nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, u), 0.0), k))

    def stepped(self, x, k):
        """floor(x) + ease(fract(x)): a step on each whole number, then a hold (continuous across them)."""
        nb = self.nb
        n = nb.math('FLOOR', x)
        return nb.add(n, self.ease(nb.sub(x, n), k))

    def smooth(self, x, e0, e1):
        return self.nb.map_range(x, e0, e1, 0.0, 1.0, clamp=True, interp='SMOOTHSTEP')

    def amp(self, ch, rest):
        """Rest + (1 - Rest) * channel: Rest is how much stays between hits."""
        nb = self.nb
        return nb.add(rest, nb.mul(nb.sub(1.0, rest), ch))

    def attr(self, name, missing):
        """A float attribute of the visualizer, `missing` where it has none."""
        nb = self.nb
        a = nb.node('GeometryNodeInputNamedAttribute', props={'data_type': 'FLOAT'}, inputs={'Name': name})
        return nb.switch('FLOAT', nb.out(a, 'Exists'), missing, nb.out(a, 'Attribute'))

    def light(self, geo, mult=None, heat=None):
        """Glow times `mult`, and `heat` added to mx_val (the surfaces run to the hot colour)."""
        nb = self.nb
        if mult is not None:
            geo = nb.store(geo, 'mx_glow', nb.mul(self.attr('mx_glow', 1.0), mult))
        if heat is not None:
            geo = nb.store(geo, 'mx_val', nb.add(self.attr('mx_val', 0.0), heat))
        return geo

    def along(self, key='Along'):
        """0..1 along the visualizer: its own length (mx_u, its width where it has none), its width, its height, or
        out from the middle."""
        nb = self.nb
        px, _py, pz = nb.sep(nb.position())
        mnx, _mny, mnz = nb.sep(self.bmin)
        ex, _ey, ez = nb.sep(nb.vmath('SUBTRACT', self.bmax, self.bmin))
        cx = nb.div(nb.sub(px, mnx), nb.math('MAXIMUM', ex, 1e-4))
        cz = nb.div(nb.sub(pz, mnz), nb.math('MAXIMUM', ez, 1e-4))
        cr = nb.clamp(nb.vmath('LENGTH', self.rel), 0.0, 1.0)
        cu = self.attr('mx_u', cx)
        return nb.menu_switch(self.g.socket(key), [('Length', cu), ('Width', cx), ('Height', cz), ('Out', cr)],
                              data_type='FLOAT')

    def piece_id(self):
        """Which piece a point belongs to: its mesh island, or its curve."""
        nb = self.nb
        im = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
        nb.link(nb.out(nb.node('GeometryNodeInputMeshIsland'), 'Island Index'), im.inputs[0])
        nb.link(nb.out(nb.node('GeometryNodeCurveOfPoint'), 'Curve Index'), im.inputs[1])
        return im.outputs[0]

    def parts(self, mode_key='Parts', size_key='Patches'):
        """Pieces (each separate part: a bar, a ring, a tube, a ball) or patches (Voronoi cells over one surface).
        -> (pieces?, a key per part, the part's centre, the way out, a soft weight inside a patch)."""
        nb = self.nb
        pid = self.piece_id()
        st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                     inputs={'Geometry': self.geo, 'Attribute': pid})
        many = nb.compare('GREATER_EQUAL', _en(st, 'Max'), 5.0)          # six pieces or more (ids 0..5)
        mode = nb.menu_switch(self.g.socket(mode_key), [('Auto', 0), ('Pieces', 1), ('Patches', 2)],
                              data_type='INT')
        is_p = nb.index_switch(mode, [many, True, False], data_type='BOOLEAN')
        P = nb.position()
        acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                      inputs={'Value': P, 'Group ID': pid})
        cnt = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                      inputs={'Value': 1.0, 'Group ID': pid})
        cp = nb.vmath('SCALE', _en(acc, 'Total'), scale=nb.div(1.0, nb.math('MAXIMUM', _en(cnt, 'Total'), 1.0)))
        vor = nb.node('ShaderNodeTexVoronoi', props={'voronoi_dimensions': '3D', 'feature': 'F1'},
                      inputs={'Vector': self.rel, 'Scale': self.g.socket(size_key)})
        key = nb.switch('VECTOR', is_p, nb.out(vor, 'Color'), nb.xyz(pid, 0.0, 0.0))
        bump = nb.switch('FLOAT', is_p, nb.map_range(nb.out(vor, 'Distance'), 0.1, 0.45, 1.0, 0.0,
                                                     interp='SMOOTHSTEP'), 1.0)
        out = nb.switch('VECTOR', is_p, nb.out(nb.node('GeometryNodeInputNormal'), 'Normal'),
                        nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', cp, self.ctr)))
        return is_p, key, cp, out, bump

    def pick(self, key, step, seed):
        """A random 0..1 per part, a new one each step."""
        nb = self.nb
        wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                     inputs={'Vector': key, 'W': nb.add(step, nb.mul(seed, 0.618034))})
        return nb.out(wn, 'Value')

    def axis(self, key='Axis'):
        return self.nb.menu_switch(self.g.socket(key), [('Front', (0.0, 1.0, 0.0)), ('Up', (0.0, 0.0, 1.0))],
                                   data_type='VECTOR')

    def copies(self, count, scale, angle, axis, weight):
        """`count` copies of the visualizer round its centre, copy j (the Index on the points) scaled `scale` and
        turned `angle` round `axis` (fields of j); its light times `weight`. -> realized geometry."""
        nb = self.nb
        base = nb.node('GeometryNodeTransform', {'Geometry': self.geo,
                                                 'Translation': nb.vmath('SCALE', self.ctr, scale=-1.0)})
        pts = nb.node('GeometryNodePoints', {'Count': count, 'Position': self.ctr})
        pts_w = nb.store(nb.out(pts, 'Points'), 'mx_fx_w', weight)
        rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': angle})
        inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts_w, 'Instance': base.outputs[0],
                                                         'Rotation': rot.outputs[0],
                                                         'Scale': nb.xyz(scale, scale, scale)})
        real = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.out(inst, 'Instances')})
        return real.outputs[0]

    def finish(self, geo):
        from .groups import _menu_default
        self.nb.link(geo, self.g.out_socket('Geometry'))
        for k, v in self.menus:
            _menu_default(self.g, k, v)
        self.t['mx_version'] = self.version
        self.t['mx_fx'] = 1
        return self.t


def _en(node, name):
    """The enabled output called `name` (nodes whose sockets change type with their data type)."""
    for s in node.outputs:
        if s.name == name and s.enabled:
            return s
    return node.outputs[name]


def _or(nb, a, b, op='OR'):
    n = nb.node('FunctionNodeBooleanMath', props={'operation': op})
    nb.link(a, n.inputs[0])
    nb.link(b, n.inputs[1])
    return n.outputs[0]


def _not(nb, a):
    n = nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'})
    nb.link(a, n.inputs[0])
    return n.outputs[0]


def _remove(nb, geo, name):
    return nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': name}).outputs[0]


def _parts_knobs(f, every='Beat'):
    f.every(every, 'New Pick', 'A new pick every half beat, beat, two beats, bar, two or four bars')
    f.menu('Parts', 'Parts', 'Auto', 'Pieces: each separate part (a bar, a ring, a tube, a ball). Patches: cells '
                                     'over one surface (an orb, a terrain). Auto: pieces when there are six or more')
    f.g.inp('Patches', 'FLOAT', 3.0, 0.5, 40.0, description='How many patches across (Patches)')
    f.seed()


# ====================================================================================== Ducky 3D
def build_pump():
    f = _FX('PUMP')
    g = f.g
    f.react('Kick', 'The channel that pumps them')
    g.inp('Share', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='How many of the pieces pump (Ducky 3D: '
                                                                          '12 %)')
    g.inp('Push', 'FLOAT', 0.25, 0.0, 3.0, description='How far they jump out, as a share of the visualizer\'s size')
    g.inp('Grow', 'FLOAT', 0.6, 0.0, 4.0, description='How much bigger they grow on a hit (0.6: 1.6 times)')
    g.inp('Flare', 'FLOAT', 4.0, 0.0, 30.0, description='How much brighter they glow on a hit (4: up to 5 times)')
    _parts_knobs(f, 'Beat')
    f.start()
    nb = f.nb
    env = nb.map_range(f.ch(), 0.02, 0.45, 0.0, 1.0)      # his kick: gated low, full well before the peak
    is_p, key, cp, out, bump = f.parts()
    r = f.pick(key, nb.math('FLOOR', f.clock()), g.socket('Seed'))
    pick = _or(nb, nb.compare('LESS_THAN', r, g.socket('Share')), _not(nb, f.curtain), 'AND')
    sel = nb.switch('FLOAT', pick, 0.0, 1.0)
    w = nb.mul(nb.mul(sel, env), bump)
    geo = f.light(f.geo, nb.madd(w, g.socket('Flare'), 1.0), w)
    P = nb.position()
    grown = nb.vmath('SCALE', nb.vmath('SUBTRACT', P, cp), scale=nb.madd(w, g.socket('Grow'), 1.0))
    push = nb.vmath('SCALE', out, scale=nb.mul(nb.mul(w, g.socket('Push')), f.R))
    p_piece = nb.vmath('ADD', nb.vmath('ADD', cp, grown), push)
    p_patch = nb.vmath('ADD', P, nb.vmath('SCALE', out, scale=nb.mul(nb.mul(w, f.R),
                                                                     nb.madd(g.socket('Grow'), 0.25,
                                                                             g.socket('Push')))))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.switch('VECTOR', is_p, p_patch,
                                                                                     p_piece)})
    return f.finish(sp.outputs[0])


def build_fewlit():
    f = _FX('FEWLIT')
    g = f.g
    f.react('Energy', 'The channel that decides how many glow')
    g.inp('Least', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', description='The share lit when it is quiet')
    g.inp('Most', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='The share lit at full')
    g.inp('Dim', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='How much the others still glow')
    g.inp('Boost', 'FLOAT', 1.0, 0.0, 10.0, description='How much brighter the lit ones get at full')
    _parts_knobs(f, 'Bar')
    f.start()
    nb = f.nb
    ch = f.ch()
    share = nb.madd(ch, nb.sub(g.socket('Most'), g.socket('Least')), g.socket('Least'))
    _is_p, key, _cp, _out, _bump = f.parts()
    r = f.pick(key, nb.math('FLOOR', f.clock()), g.socket('Seed'))
    lit = nb.switch('FLOAT', nb.compare('LESS_THAN', r, share), 0.0, 1.0)
    mult = nb.mixf(lit, g.socket('Dim'), nb.madd(ch, g.socket('Boost'), 1.0))
    geo = f.light(f.geo, mult, nb.mul(lit, nb.madd(ch, 0.5, 0.2)))
    return f.finish(geo)


def build_twinkle():
    f = _FX('TWINKLE')
    g = f.g
    f.react('Hats', 'The channel that makes more of them')
    g.inp('Amount', 'FLOAT', 0.6, 0.0, 3.0, description='How many more twinkle on a hit')
    g.inp('Base', 'FLOAT', 0.1, 0.0, 1.0, subtype='FACTOR', description='How many twinkle anyway')
    g.inp('Sparkle', 'FLOAT', 10.0, 0.0, 40.0, description='How bright a twinkle is')
    g.inp('Size', 'FLOAT', 6.0, 0.2, 50.0, description='The noise that moves the twinkles over it (bigger: finer)')
    g.inp('Speed', 'FLOAT', 0.35, 0.0, 5.0, description='How fast the twinkles move, per beat (the motion that isn\'t '
                                                        'the music)')
    f.seed()
    f.start()
    nb = f.nb
    ch = f.ch()
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(nb.index(), 0.0, 0.0), 'W': g.socket('Seed')})
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': f.rel, 'W': nb.madd(f.beat, g.socket('Speed'), nb.mul(g.socket('Seed'), 0.37)),
                         'Scale': g.socket('Size'), 'Detail': 1.0, 'Roughness': 0.5})
    m = nb.mixf(0.5, nb.out(wn, 'Value'), nb.out(nz, 'Fac'))   # his: Mix(random, 4D noise, 0.5) over a stop
    share = nb.clamp(nb.madd(nb.mul(ch, g.socket('Amount')), 0.4, g.socket('Base')))
    stop = nb.madd(share, -0.72, 0.86)                          # quiet: 0.86 (a few) .. a hit lowers it
    tw = f.smooth(m, stop, nb.add(stop, 0.03))
    mult = nb.madd(nb.mul(tw, g.socket('Sparkle')), nb.madd(ch, 0.65, 0.35), 1.0)
    geo = f.light(f.geo, mult, nb.mul(tw, nb.madd(ch, 0.5, 1.0)))
    return f.finish(geo)


def build_basswarp():
    f = _FX('BASSWARP')
    g = f.g
    f.react('Bass', 'The channel that pushes the noise')
    g.inp('Amount', 'FLOAT', 0.22, 0.0, 2.0, description='How far it warps at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How much stays warped when it is quiet')
    g.inp('Size', 'FLOAT', 1.0, 0.1, 20.0, description='The noise\'s size (bigger: smaller bumps)')
    g.inp('Push', 'FLOAT', 1.5, 0.0, 10.0, description='How far the bass moves the noise through its fourth '
                                                       'dimension (Ducky 3D: only the song moves it)')
    g.inp('Drift', 'FLOAT', 0.04, 0.0, 2.0, description='How far it drifts on its own each beat')
    f.seed()
    f.start()
    nb = f.nb
    ch = f.ch()
    w = nb.add(nb.madd(ch, g.socket('Push'), nb.mul(f.beat, g.socket('Drift'))), nb.mul(g.socket('Seed'), 0.37))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': f.rel, 'W': w, 'Scale': g.socket('Size'), 'Detail': 0.5, 'Roughness': 0.5})
    v = nb.vmath('SUBTRACT', nb.out(nz, 'Color'), nb.xyz(0.5, 0.5, 0.5))      # centred, or it all drifts one way
    k = nb.mul(nb.mul(nb.mul(g.socket('Amount'), f.R), f.amp(ch, g.socket('Rest'))), 2.0)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': f.geo, 'Offset': nb.vmath('SCALE', v, scale=k)})
    return f.finish(sp.outputs[0])


def build_spin():
    f = _FX('SPIN')
    g = f.g
    g.inp('Turn', 'FLOAT', math.radians(90.0), -2 * math.pi, 2 * math.pi, subtype='ANGLE',
          description='The turn on each step (whole steps of a turn, so it loops)')
    f.every('Bar')
    g.inp('Snap', 'FLOAT', 4.0, 1.0, 20.0, description='How sharply it turns on the step, then holds (1: an even '
                                                       'turn all the way)')
    f.react('Kick', 'The channel that nudges it')
    g.inp('Nudge', 'FLOAT', math.radians(4.0), -math.pi, math.pi, subtype='ANGLE',
          description='The extra turn on a hit')
    g.inp('Drift', 'FLOAT', math.radians(2.0), -math.pi, math.pi, subtype='ANGLE',
          description='Its own slow turn, per beat (the motion that isn\'t the music)')
    f.menu('Axis', 'Axis', 'Up', 'Up: turns round like a turntable. Front: turns in the picture')
    g.inp('Twist', 'FLOAT', 0.0, -3.0, 3.0, description='Turns the top more than the bottom')
    f.start()
    nb = f.nb
    ang = nb.add(nb.add(nb.mul(g.socket('Turn'), f.stepped(f.clock(), g.socket('Snap'))),
                        nb.mul(f.ch(), g.socket('Nudge'))), nb.mul(f.beat, g.socket('Drift')))
    _x, _y, pz = nb.sep(nb.position())
    _mx, _my, mnz = nb.sep(f.bmin)
    _ex, _ey, ez = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    h = nb.clamp(nb.div(nb.sub(pz, mnz), nb.math('MAXIMUM', ez, 0.01)))
    ang_p = nb.mul(ang, nb.madd(g.socket('Twist'), nb.madd(h, 2.0, -1.0), 1.0))
    rot = nb.node('ShaderNodeVectorRotate', props={'rotation_type': 'AXIS_ANGLE'},
                  inputs={'Vector': nb.position(), 'Center': f.ctr, 'Axis': f.axis(), 'Angle': ang_p})
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': f.geo, 'Position': nb.out(rot, 'Vector')})
    return f.finish(sp.outputs[0])


# ====================================================================================== CGMatter
def build_pulse():
    f = _FX('PULSE')
    g = f.g
    f.menu('Along', 'Along', 'Length', 'Length: along the visualizer itself. Width, Height. Out: from the middle '
                                       'out')
    f.every('Beat', 'Every', 'A pulse every half beat, beat, two beats, bar, two or four bars')
    f.react('Kick', 'The channel that makes it bigger')
    g.inp('Width', 'FLOAT', 0.15, 0.01, 1.0, subtype='FACTOR', description='The pulse\'s length, as a share of the way')
    g.inp('Swell', 'FLOAT', 0.015, 0.0, 1.0, description='How far it swells out, as a share of the visualizer\'s '
                                                         'size')
    g.inp('Glow', 'FLOAT', 2.5, 0.0, 30.0, description='How bright the pulse is')
    g.inp('Rest', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', description='How big it stays between hits')
    g.inp('Reverse', 'BOOL', False, description='Run the other way')
    f.start()
    nb = f.nb
    c = f.along()
    w = g.socket('Width')
    pos = nb.sub(nb.mul(nb.math('FRACT', f.clock()), nb.madd(w, 2.0, 1.0)), w)     # enters and leaves the ends
    pos = nb.switch('FLOAT', g.socket('Reverse'), pos, nb.sub(1.0, pos))
    bell = nb.sub(1.0, f.smooth(nb.math('ABSOLUTE', nb.sub(c, pos)), 0.0, w))
    k = nb.mul(bell, f.amp(f.ch(), g.socket('Rest')))
    geo = f.light(f.geo, nb.madd(k, g.socket('Glow'), 1.0), nb.mul(k, 0.6))
    off = nb.vmath('SCALE', nb.out(nb.node('GeometryNodeInputNormal'), 'Normal'),
                   scale=nb.mul(nb.mul(k, g.socket('Swell')), f.R))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': off})
    return f.finish(sp.outputs[0])


def build_sphere():
    f = _FX('SPHERE')
    g = f.g
    f.react('Bass', 'The channel that pulls it in')
    f.menu('Into', 'Into', 'Auto', 'Ball: pulled into a ball round its middle. Ring: a long shape (a waveform) bent '
                                   'round into a ring facing you. Auto: a ring when it is long and flat, else a ball')
    g.inp('Amount', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description='How far into a ball (or round into a ring) '
                                                                         'at full')
    g.inp('Rest', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='How much of it stays when it is quiet')
    g.inp('Size', 'FLOAT', 1.0, 0.1, 3.0, description='The ball\'s or ring\'s size against the visualizer\'s')
    f.start()
    nb = f.nb
    m = nb.clamp(nb.mul(g.socket('Amount'), f.amp(f.ch(), g.socket('Rest'))))
    # a hidden-line curtain would tear across the ball: it goes while the shape is pulled in
    dl = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': f.geo, 'Selection': _or(nb, f.curtain, nb.compare('GREATER_THAN', m, 0.02),
                                                             'AND')})
    P = nb.position()
    d = nb.vmath('SUBTRACT', P, f.ctr)
    dist = nb.vmath('LENGTH', d)
    # Ball (his spherize): each point out along its direction from the middle. Near the middle that direction
    # flips from point to point (a line through it would be flung across the ball), so the middle stays put.
    st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                 inputs={'Geometry': f.geo, 'Selection': _not(nb, f.curtain), 'Attribute': dist})
    ball = nb.vmath('ADD', f.ctr, nb.vmath('SCALE', nb.vmath('NORMALIZE', d),
                                           scale=nb.mul(_en(st, 'Mean'), g.socket('Size'))))
    p_ball = nb.mixv(nb.mul(m, f.smooth(nb.div(dist, f.R), 0.0, 0.3)), P, ball)
    # Ring: bent round the camera's axis (Y) along its width, a full turn at full; the middle stays on top, the
    # height becomes the ring's thickness, the depth stays (a waveform's trails become a tunnel of rings)
    px, py, pz = nb.sep(P)
    cx, _cy, cz = nb.sep(f.ctr)
    ex, ey, ez = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    L = nb.math('MAXIMUM', ex, 1e-3)
    mm = nb.math('MAXIMUM', m, 0.02)
    rho = nb.div(L, nb.mul(mm, 2 * math.pi))                   # the bend's radius: a full turn when m is 1
    al = nb.div(nb.sub(px, cx), rho)
    rr = nb.add(rho, nb.sub(pz, cz))
    lift = nb.mul(nb.div(L, 2 * math.pi), mm)                   # a whole ring sits round the middle
    bent = nb.xyz(nb.madd(rr, nb.math('SINE', al), cx), py,
                  nb.add(nb.sub(nb.madd(rr, nb.math('COSINE', al), cz), rho), lift))
    bent = nb.vmath('ADD', f.ctr, nb.vmath('SCALE', nb.vmath('SUBTRACT', bent, f.ctr),
                                           scale=nb.mixf(m, 1.0, g.socket('Size'))))
    p_ring = nb.mixv(nb.clamp(nb.div(m, 0.02)), P, bent)        # (fades in over the first 2 %)
    into = nb.menu_switch(g.socket('Into'), [('Auto', 0), ('Ball', 1), ('Ring', 2)], data_type='INT')
    flat = nb.compare('GREATER_THAN', ex, nb.mul(nb.math('MAXIMUM', ey, ez), 2.0))
    ring = nb.index_switch(into, [flat, False, True], data_type='BOOLEAN')
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': dl.outputs[0],
                                             'Position': nb.switch('VECTOR', ring, p_ball, p_ring)})
    return f.finish(sp.outputs[0])


def build_zoom():
    f = _FX('ZOOM')
    g = f.g
    g.inp('Copies', 'INT', 4, 2, 8, description='Levels of the zoom: the visualizer and its copies')
    f.every('Beat', 'Every', 'One level every half beat, beat, two beats, bar, two or four bars')
    g.inp('Snap', 'FLOAT', 3.0, 1.0, 20.0, description='How sharply it zooms on the step, then holds (1: an even '
                                                       'zoom all the way)')
    g.inp('Ratio', 'FLOAT', 2.0, 1.1, 4.0, description='Each level this much bigger than the next (CGMatter: 2)')
    g.inp('Turn', 'FLOAT', math.radians(60.0), -math.pi, math.pi, subtype='ANGLE',
          description='Each level turned this much (CGMatter: 60 degrees)')
    f.menu('Axis', 'Axis', 'Front', 'Front: the levels turn in the picture. Up: they turn round')
    g.inp('Fade', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='Each level\'s glow against the one before')
    f.react('Kick', 'The channel that flashes them')
    g.inp('Flash', 'FLOAT', 1.0, 0.0, 10.0, description='Extra glow on a hit')
    f.start()
    nb = f.nb
    e = f.ease(nb.math('FRACT', f.clock()), g.socket('Snap'))
    j = nb.index()
    lev = nb.sub(j, e)                                     # a level on, copy j is where copy j - 1 was
    scale = nb.math('POWER', g.socket('Ratio'), nb.mul(lev, -1.0))
    w = nb.math('POWER', g.socket('Fade'), nb.math('MAXIMUM', lev, 0.0))
    first = nb.compare('EQUAL', j, 0, data_type='INT')
    last = nb.compare('EQUAL', j, nb.math('SUBTRACT', g.socket('Copies'), 1.0), data_type='INT')
    w = nb.mul(w, nb.switch('FLOAT', first, 1.0, nb.sub(1.0, e)))      # the biggest fades out as it grows ...
    w = nb.mul(w, nb.switch('FLOAT', last, 1.0, e))                    # ... the smallest fades in
    geo = f.copies(g.socket('Copies'), scale, nb.mul(lev, g.socket('Turn')), f.axis(), w)
    geo = f.light(geo, nb.mul(f.attr('mx_fx_w', 1.0), nb.madd(f.ch(), g.socket('Flash'), 1.0)))
    return f.finish(_remove(nb, geo, 'mx_fx_w'))


def build_echo():
    f = _FX('ECHO')
    g = f.g
    g.inp('Echoes', 'INT', 3, 1, 8, description='Copies around the visualizer, each a little bigger')
    g.inp('Spread', 'FLOAT', 0.12, 0.0, 1.0, description='How much bigger each echo is')
    g.inp('Lag', 'FLOAT', 3.0, 0.0, 24.0, description='How many frames each echo follows behind the one inside it')
    g.inp('Turn', 'FLOAT', math.radians(30.0), -math.pi, math.pi, subtype='ANGLE',
          description='The turn on a full kick (or on each beat or bar)')
    f.menu('Turns On', 'TurnsOn', 'Kicks', 'Kicks: each kick turns them, by how hard it is. Beats, Bars: a turn on '
                                           'each one')
    g.inp('Snap', 'FLOAT', 3.0, 1.0, 20.0, description='How sharply a beat or bar turn lands, then holds')
    f.menu('Axis', 'Axis', 'Front', 'Front: they swing in the picture. Up: they swing round')
    g.inp('Fade', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='Each echo\'s glow against the one inside it')
    g.inp('Hold', 'BOOL', True, description='Keep the visualizer itself still: only its echoes swing after it and '
                                            'settle back')
    f.start()
    nb, C = f.nb, f.C
    j = nb.index()
    fj = nb.sub(C.frame, nb.mul(j, g.socket('Lag')))       # echo j reads the song a few frames ago
    snap = g.socket('Snap')
    now = C.frame

    def clocks(fr):
        return (C.chan_at('ch_kick_acc', fr), f.stepped(C.chan_at('ch_beat', fr), snap),
                f.stepped(C.chan_at('ch_bar', fr), snap))
    cj, c0 = clocks(fj), clocks(now)
    both = nb.menu_switch(g.socket('TurnsOn'), [(lab, nb.xyz(a, b, 0.0)) for lab, a, b in
                                                zip(('Kicks', 'Beats', 'Bars'), cj, c0)], data_type='VECTOR')
    vj, v0, _z = nb.sep(both)
    hold = nb.switch('FLOAT', g.socket('Hold'), 0.0, 1.0)
    ang = nb.mul(g.socket('Turn'), nb.sub(vj, nb.mul(v0, hold)))
    scale = nb.madd(j, g.socket('Spread'), 1.0)
    w = nb.math('POWER', g.socket('Fade'), j)
    geo = f.copies(nb.math('ADD', g.socket('Echoes'), 1.0), scale, ang, f.axis(), w)
    geo = f.light(geo, f.attr('mx_fx_w', 1.0))
    return f.finish(_remove(nb, geo, 'mx_fx_w'))


def build_rings():
    f = _FX('RINGS')
    g = f.g
    f.every('Beat', 'Every', 'A new ring every half beat, beat, two beats, bar, two or four bars')
    g.inp('Rings', 'INT', 3, 1, 4, description='Rings at once')
    g.inp('Life', 'FLOAT', 3.0, 0.25, 8.0, description='How many steps a ring takes to cross')
    g.inp('Width', 'FLOAT', 0.03, 0.005, 0.5, description='Ring width, as a share of the size')
    f.react('Kick', 'The channel that fattens them')
    g.inp('Fatten', 'FLOAT', 2.0, 0.0, 10.0, description='A full hit makes a ring this much wider')
    g.inp('Glow', 'FLOAT', 8.0, 0.0, 40.0, description='How bright the rings are')
    g.inp('Lift', 'FLOAT', 0.0, 0.0, 0.5, description='The rings also lift what they cross')
    f.start()
    nb = f.nb
    u = nb.math('FRACT', f.clock())
    d = nb.vmath('LENGTH', f.rel)
    eps = nb.mul(g.socket('Width'), nb.madd(f.ch(), g.socket('Fatten'), 1.0))
    tot = None
    for i in range(4):                                    # the ring started i steps ago
        age = nb.div(nb.add(u, float(i)), g.socket('Life'))
        fade = nb.clamp(nb.sub(1.0, age))
        vis = nb.switch('FLOAT', nb.compare('LESS_THAN', float(i), g.socket('Rings')), 0.0, 1.0)
        line = nb.sub(1.0, f.smooth(nb.math('ABSOLUTE', nb.sub(d, nb.mul(age, 1.05))), nb.mul(eps, 0.35), eps))
        v = nb.mul(nb.mul(line, fade), vis)
        tot = v if tot is None else nb.math('MAXIMUM', tot, v)
    geo = f.light(f.geo, nb.madd(tot, g.socket('Glow'), 1.0), tot)
    off = nb.vmath('SCALE', nb.out(nb.node('GeometryNodeInputNormal'), 'Normal'),
                   scale=nb.mul(nb.mul(tot, g.socket('Lift')), f.R))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': off})
    return f.finish(sp.outputs[0])


def build_draw():
    f = _FX('DRAW')
    g = f.g
    f.menu('Along', 'Along', 'Length', 'Length: along the visualizer itself. Width, Height. Out: from the middle '
                                       'out')
    f.menu('Drawn By', 'DrawnBy', 'Steps', 'Steps: it draws itself on over each step, holds, and clears just before '
                                           'the next. The Channel: the louder, the more of it is drawn')
    f.every('Bar', 'Every', 'Steps: a drawing every half beat, beat, two beats, bar, two or four bars')
    f.react('Mix', 'The Channel: what draws it')
    f.menu('From', 'From', 'Start', 'Start: from one end. Middle: out both ways from the middle')
    g.inp('Draw Time', 'FLOAT', 0.5, 0.05, 0.85, subtype='FACTOR', description='Steps: the share of the step spent '
                                                                               'drawing')
    g.inp('Rest', 'FLOAT', 0.1, 0.0, 1.0, subtype='FACTOR', description='The Channel: how much stays drawn when it '
                                                                        'is quiet')
    g.inp('Head', 'FLOAT', 4.0, 0.0, 30.0, description='How bright the drawing tip glows')
    f.start()
    nb = f.nb
    c = f.along()
    mid = nb.menu_switch(g.socket('From'), [('Start', 0), ('Middle', 1)], data_type='INT')
    c = nb.switch('FLOAT', nb.compare('EQUAL', mid, 1, data_type='INT'), c,
                  nb.mul(nb.math('ABSOLUTE', nb.sub(c, 0.5)), 2.0))
    u = nb.math('FRACT', f.clock())
    end_s = f.ease(nb.clamp(nb.div(u, g.socket('Draw Time'))), 2.0)
    start_s = f.smooth(u, 0.85, 1.0)                      # clears in the last part of the step
    end_c = nb.clamp(f.amp(f.ch(), g.socket('Rest')))
    by = nb.menu_switch(g.socket('DrawnBy'), [('Steps', 0), ('The Channel', 1)], data_type='INT')
    chan = nb.compare('EQUAL', by, 1, data_type='INT')
    end = nb.switch('FLOAT', chan, end_s, end_c)
    start = nb.switch('FLOAT', chan, start_s, 0.0)
    gone = _or(nb, nb.compare('GREATER_THAN', c, nb.add(end, 1e-4)), nb.compare('LESS_THAN', c, start))
    head = nb.mul(nb.sub(1.0, f.smooth(nb.sub(end, c), 0.0, 0.05)), nb.sub(1.0, f.smooth(end, 0.97, 1.0)))
    geo = f.light(f.geo, nb.madd(head, g.socket('Head'), 1.0), head)
    # part drawn, a hidden-line curtain would hang where its line isn't yet: the curtains wait for the whole drawing
    part = _or(nb, nb.compare('LESS_THAN', end, 0.999), nb.compare('GREATER_THAN', start, 0.001))
    dc = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': geo, 'Selection': _or(nb, f.curtain, part, 'AND')})
    dl = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                 inputs={'Geometry': dc.outputs[0], 'Selection': gone})
    return f.finish(dl.outputs[0])


def build_hum():
    f = _FX('HUM')
    g = f.g
    f.react('Hats', 'The channel that shakes it')
    g.inp('Amount', 'FLOAT', 0.015, 0.0, 0.5, description='How far it shakes at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='How much it shakes when it is quiet')
    f.menu('Grain', 'Grain', 'Pieces', 'Pieces: each part shakes whole. Points: every point on its own (a shimmer)')
    f.seed()
    f.start()
    nb = f.nb
    grain = nb.menu_switch(g.socket('Grain'), [('Pieces', 0), ('Points', 1)], data_type='INT')
    key = nb.switch('VECTOR', nb.compare('EQUAL', grain, 1, data_type='INT'), nb.xyz(f.piece_id(), 0.0, 0.0),
                    nb.xyz(nb.index(), 0.5, 0.0))
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': key, 'W': g.socket('Seed')})
    way = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.out(wn, 'Color'), nb.xyz(0.5, 0.5, 0.5)))
    osc = nb.math('SINE', nb.madd(nb.scene_frame(), E_PI, nb.mul(nb.out(wn, 'Value'), 2 * math.pi)))
    k = nb.mul(nb.mul(nb.mul(osc, g.socket('Amount')), f.R), f.amp(f.ch(), g.socket('Rest')))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': f.geo, 'Offset': nb.vmath('SCALE', way, scale=k)})
    return f.finish(sp.outputs[0])


_BUILD = {'PUMP': build_pump, 'FEWLIT': build_fewlit, 'TWINKLE': build_twinkle, 'BASSWARP': build_basswarp,
          'SPIN': build_spin, 'PULSE': build_pulse, 'SPHERE': build_sphere, 'ZOOM': build_zoom, 'ECHO': build_echo,
          'RINGS': build_rings, 'DRAW': build_draw, 'HUM': build_hum}
for _f in _BUILD.values():
    _f.version = FX_VERSION
# the Sim Lab's line sims (effects_sim.py: it reads _FX and the helpers above, and keeps its own version)
from . import effects_sim as _sim  # noqa: E402
EFFECTS.update(_sim.EFFECTS)
GROUPS.append(('Sim Lab', list(_sim.ORDER)))
ORDER = [k for _, ks in GROUPS for k in ks]
_BUILD.update(_sim.BUILD)
# v26: the artists' pattern and repeat effects (effects_v26.py), after the Sim Lab's
from . import effects_v26 as _v26  # noqa: E402
EFFECTS.update(_v26.EFFECTS)
for _a, _ks in _v26.GROUPS:
    GROUPS.append((_a, list(_ks)))
ORDER = [k for _, ks in GROUPS for k in ks]
_BUILD.update(_v26.BUILD)
BUILDERS = {group_of(k): fn for k, fn in _BUILD.items()}


# ====================================================================================== on a visualizer
def is_fx(m):
    return m.type == 'NODES' and m.node_group is not None and m.node_group.name.startswith(PREFIX)


def fx_mods(obj):
    """The effects on a visualizer, in the order they run."""
    return [m for m in obj.modifiers if is_fx(m)] if obj is not None else []


def kind_of(m):
    return key_of_group(m.node_group.name) if is_fx(m) else None


def add(obj, key, inputs=None):
    """Stack an effect on a visualizer (after everything on it: its own modifier, Balls, the other effects)."""
    from . import groups, layers, materials
    tree = groups.ensure(group_of(key))
    m = obj.modifiers.new(EFFECTS[key][0], 'NODES')
    m.node_group = tree
    layers.wire_data(m)
    try:                                         # the hidden-line curtains' (Waveform, Spectrum): not the shape
        layers.set_input(m, 'Curtain Material', materials.black_material())
    except Exception as e:
        print('Mixxer effect %s curtain: %s' % (key, e))
    names = {i.name for i in layers._iface_inputs(tree)}
    if 'FX Material' in names:                   # what it adds (trails, arcs) wears the visualizer's own material
        vm = layers.viz_mod(obj)
        mat = None
        if vm is not None:
            try:
                mat = layers.get_input(vm, 'Material')
            except KeyError:
                pass
        if mat is None and obj.active_material is not None:
            mat = obj.active_material
        if mat is not None:
            layers.set_input(m, 'FX Material', mat)
    if 'Paths' in names:                         # the precomputed paths it follows (simpaths.py)
        layers.set_input(m, 'Paths', _sim.data_for(key))
    for k, v in (inputs or {}).items():
        try:
            layers.set_input(m, k, v)
        except Exception as e:
            print('Mixxer effect %s %s=%r: %s' % (key, k, v, e))
    obj.update_tag()
    return m


def remove(obj, m):
    obj.modifiers.remove(m)
    obj.update_tag()


def move(obj, m, step):
    """One place earlier (-1) or later (+1) in the stack; never before the visualizer's own modifier."""
    from . import layers
    mods = list(obj.modifiers)
    i = mods.index(m)
    j = i + step
    vm = layers.viz_mod(obj)
    lo = mods.index(vm) + 1 if vm is not None else 0
    if j < lo or j >= len(mods):
        return False
    obj.modifiers.move(i, j)
    obj.update_tag()
    return True
