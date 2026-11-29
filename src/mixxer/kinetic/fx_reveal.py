"""
kinetic.fx_reveal - reveal / dissolve / hologram effect groups (Sanctus spin-offs).

Each builder takes the group name and, for the pattern effects, one of fxlib.PATTERNS (built into the group, so a
shader only pays for the pattern it uses).
"""
import math

from .fxlib import (BASE_IN, PATTERN_IN, JIT, _io, _world, _front, _jitter, _behind, _band, _out, _grid_lines, _wire,
                    _arrival, new_group, time_value)


def _s2(nb, o, vec, wv, size, pattern, amount, scale=3.0):
    s = _arrival(nb, o, vec, wv, size, pattern)
    j = JIT.get(pattern, 1.0)
    if j <= 0.0:
        return s, 0.0
    amt = nb.mul(amount, j)
    return _jitter(nb, s, wv, scale, amt), amt


# ---------------------------------------------------------------------------- scan reveal
def build_scan_reveal(name='KFX_ScanReveal', pattern='sweep'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (1.0, 0.0, 0.0), None, None, 'Sweep direction in machine space (+X = rear to front)'),
        *PATTERN_IN,
        ('Edge Width', 'float', 0.035, 0.0, 1.0), ('Edge Color', 'color', (0.25, 0.85, 1.0)),
        ('Edge Strength', 'float', 3.5, 0.0, 10000.0), ('Holo Color', 'color', (0.04, 0.32, 1.0)),
        ('Holo Strength', 'float', 1.0, 0.0, 1000.0), ('Grid Scale', 'float', 5.0, 0.0, 1000.0),
        ('Noise', 'float', 0.03, 0.0, 1.0),
        ('Echoes', 'int', 0, 0, 3, 'Fainter scan lines trailing the front (0-3)'),
        ('Echo Spacing', 'float', 0.07, 0.0, 1.0, 'Gap between echo lines (fraction of the sweep)')],
        desc='Spin-off of Digital Desintegration + Wire Reveal: a scan front crosses the whole machine, hologram ahead, real behind.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    s2, amt = _s2(nb, o, vec, wv, size, pattern, o['Noise'])
    f = _front(nb, prog, o['Edge Width'], nb.add(amt, nb.mul(o['Echoes'], o['Echo Spacing'])))
    real = _behind(nb, s2, f, nb.mul(o['Edge Width'], 0.5))
    band = _band(nb, s2, f, o['Edge Width'])
    echo = None
    for k in (1, 2, 3):
        fk = nb.sub(f, nb.mul(o['Echo Spacing'], float(k)))
        bk = nb.mul(_band(nb, s2, fk, nb.mul(o['Edge Width'], 0.6)),
                    nb.mul(nb.math('GREATER_THAN', o['Echoes'], k - 0.5), 0.6 ** k))
        echo = bk if echo is None else nb.add(echo, bk)
    rim = nb.pw(nb.layer_weight(0.35).outputs['Facing'], 1.6)
    grid = _grid_lines(nb, wv, o['Grid Scale'])
    wire = _wire(nb, 0.9)
    e = nb.add(nb.add(nb.mul(rim, 1.2), 0.12), nb.add(nb.mul(grid, 0.9), nb.mul(wire, 2.5)))
    holo = nb.mixs(nb.transparent(), nb.emission(o['Holo Color'], nb.mul(e, o['Holo Strength'])),
                   nb.clamp01(nb.add(0.35, nb.mul(rim, 0.6))))
    mixed = nb.mixs(holo, sh, real)
    # the scan plane glows softly and burns bright along grid / mesh lines: no white flood on big flat faces
    lines = nb.clamp01(nb.add(grid, wire))
    amt_e = nb.add(nb.mul(band, nb.add(0.3, nb.mul(lines, 1.4))), nb.mul(echo, nb.add(0.12, nb.mul(lines, 1.0))))
    edge = nb.emission(o['Edge Color'], nb.mul(amt_e, o['Edge Strength']))
    _out(nb, gout, nb.adds(mixed, edge))
    return g


# ---------------------------------------------------------------------------- dissolve
def build_dissolve(name='KFX_Dissolve', pattern='sweep'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (0.0, 0.0, 1.0), None, None, 'Build direction (+Z = from the ground up)'),
        *PATTERN_IN,
        ('Noise Scale', 'float', 2.5, 0.0, 1000.0), ('Noise Amount', 'float', 0.12, 0.0, 1.0),
        ('Edge Width', 'float', 0.025, 0.0, 1.0), ('Edge Color', 'color', (1.0, 0.33, 0.06)),
        ('Edge Color 2', 'color', (1.0, 0.62, 0.25), None, None, 'Hot core of the edge, next to the solid surface'),
        ('Edge Strength', 'float', 25.0, 0.0, 10000.0),
        ('Embers', 'float', 0.0, 0.0, 1.0, 'Glowing specks drifting up just ahead of the edge'),
        ('Ember Color', 'color', (1.0, 0.45, 0.08))],
        desc='Spin-off of Digital Desintegration: the machine materialises (Progress 0 -> 1) behind a burning edge.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    s = _arrival(nb, o, vec, wv, size, pattern)
    j = JIT.get(pattern, 1.0)
    amt = nb.mul(o['Noise Amount'], j) if j > 0 else 0.0
    s2 = _jitter(nb, s, wv, o['Noise Scale'], amt, detail=4.0) if j > 0 else s
    f = _front(nb, prog, o['Edge Width'], amt)
    solid = nb.maprange(s2, nb.sub(f, 0.002), f, 1.0, 0.0, 'LINEAR')
    glow = nb.mul(nb.maprange(nb.sub(f, s2), 0.0, o['Edge Width'], 1.0, 0.0, 'SMOOTHSTEP'), solid)
    hot = nb.mixc(o['Edge Color'], o['Edge Color 2'], nb.pw(glow, 4.0))
    mixed = nb.mixs(nb.transparent(), sh, solid)
    out = nb.adds(mixed, nb.emission(hot, nb.mul(glow, o['Edge Strength'])))
    # embers: specks rising through the band just ahead of the edge, twinkling
    t = time_value(nb)
    ev = nb.vmath('ADD', wv, nb.comb(0.0, 0.0, nb.mul(t, -0.22)))
    vo = nb.voronoi(ev, scale=26.0, feature='F1')
    r, _, _ = nb.sep(vo.outputs['Color'])
    speck = nb.mul(nb.maprange(vo.outputs['Distance'], 0.0, 0.07, 1.0, 0.0, 'SMOOTHSTEP'), nb.math('GREATER_THAN', r, 0.55))
    ahead = nb.mul(nb.maprange(nb.sub(s2, f), 0.0, nb.mul(o['Edge Width'], 8.0), 1.0, 0.0, 'SMOOTHSTEP'), nb.one_minus(solid))
    tw = nb.add(0.55, nb.mul(0.45, nb.sin(nb.add(nb.mul(t, 9.0), nb.mul(r, 40.0)))))
    emb = nb.mul(nb.mul(nb.mul(speck, ahead), nb.mul(tw, o['Embers'])), nb.mul(o['Edge Strength'], 0.6))
    _out(nb, gout, nb.adds(out, nb.emission(o['Ember Color'], emb)))
    return g


# ---------------------------------------------------------------------------- wire reveal
def build_wire_reveal(name='KFX_WireReveal', pattern='sweep'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (0.0, 0.0, 1.0), None, None, 'Reveal direction (+Z = from the ground up)'),
        *PATTERN_IN,
        ('Wire Color', 'color', (0.15, 0.65, 1.0)), ('Wire Strength', 'float', 5.0, 0.0, 10000.0),
        ('Wire Size', 'float', 1.0, 0.0, 10.0, 'Wire thickness in pixels'),
        ('Edge Width', 'float', 0.03, 0.0, 1.0), ('Edge Color', 'color', (0.75, 0.92, 1.0)),
        ('Edge Strength', 'float', 10.0, 0.0, 10000.0),
        ('Fill Delay', 'float', 0.3, 0.0, 1.0, 'How far the solid surface trails the wires'),
        ('Ghost', 'float', 0.15, 0.0, 1.0, 'Faint surface glow while only the wires are there'),
        ('Noise', 'float', 0.02, 0.0, 1.0)],
        desc='Spin-off of Wire Reveal: the machine is invisible, its wires draw on, then the real surface fills in.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    s2, amt = _s2(nb, o, vec, wv, size, pattern, o['Noise'])
    w = o['Edge Width']
    fw = _front(nb, prog, w, nb.add(amt, o['Fill Delay']))
    fs = nb.sub(fw, o['Fill Delay'])
    wired = _behind(nb, s2, fw, nb.mul(w, 0.5))
    solid = _behind(nb, s2, fs, w)
    band = _band(nb, s2, fw, w)
    wire = _wire(nb, o['Wire Size'])
    rim = nb.pw(nb.layer_weight(0.3).outputs['Facing'], 2.0)
    vis = nb.mixs(nb.transparent(), sh, solid)
    fade = nb.one_minus(solid)      # the wires go out where the real surface has filled in: it ends as the machine
    we = nb.mul(nb.mul(nb.add(nb.mul(wire, o['Wire Strength']), nb.mul(rim, nb.mul(o['Ghost'], 3.0))), wired), fade)
    ee = nb.mul(nb.mul(band, nb.add(0.3, nb.mul(wire, 1.7))), o['Edge Strength'])
    out = nb.adds(nb.adds(vis, nb.emission(o['Wire Color'], we)), nb.emission(o['Edge Color'], ee))
    _out(nb, gout, out)
    return g


# ---------------------------------------------------------------------------- blueprint
def build_blueprint(name='KFX_Blueprint', pattern='sweep'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (1.0, 0.0, 0.0)), *PATTERN_IN,
        ('Paper Color', 'color', (0.003, 0.012, 0.045)), ('Line Color', 'color', (0.22, 0.52, 1.0)),
        ('Line Strength', 'float', 1.6, 0.0, 1000.0), ('Grid Scale', 'float', 4.0, 0.0, 1000.0),
        ('Edge Width', 'float', 0.03, 0.0, 1.0), ('Edge Strength', 'float', 10.0, 0.0, 10000.0)],
        desc='Spin-off of Wireframe / Wire Reveal: a blueprint drawing of the machine that a scan front turns into the real thing.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    grid = _grid_lines(nb, wv, o['Grid Scale'], 0.02)
    wire = _wire(nb, 1.0)
    rim = nb.pw(nb.layer_weight(0.3).outputs['Facing'], 2.0)
    ink = nb.clamp01(nb.add(nb.mul(wire, 0.8), nb.add(nb.mul(grid, 0.25), nb.mul(rim, 0.1))))
    col = nb.mixc(o['Paper Color'], o['Line Color'], ink)
    bp = nb.emission(col, nb.lerp(0.45, o['Line Strength'], ink))
    s = _arrival(nb, o, vec, wv, size, pattern)
    j = JIT.get(pattern, 1.0)
    s2 = _jitter(nb, s, wv, 2.0, 0.015 * j) if j > 0 else s
    f = _front(nb, prog, o['Edge Width'], 0.015 * j)
    real = _behind(nb, s2, f, nb.mul(o['Edge Width'], 0.4))
    band = _band(nb, s2, f, o['Edge Width'])
    mixed = nb.mixs(bp, sh, real)
    _out(nb, gout, nb.adds(mixed, nb.emission(o['Line Color'], nb.mul(band, o['Edge Strength']))))
    return g


# ---------------------------------------------------------------------------- hologram
def build_hologram(name='KFX_Hologram'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Color', 'color', (0.08, 0.6, 1.0)), ('Strength', 'float', 2.2, 0.0, 1000.0),
        ('Rim', 'float', 1.8, 0.1, 10.0), ('Line Density', 'float', 16.0, 0.0, 1000.0),
        ('Line Speed', 'float', 0.6, -100.0, 100.0), ('Flicker', 'float', 0.25, 0.0, 1.0),
        ('Opacity', 'float', 0.3, 0.0, 1.0), ('Wire', 'float', 0.6, 0.0, 10.0),
        ('Grid', 'float', 0.0, 0.0, 10.0, 'World grid lines over the hologram'),
        ('Grid Scale', 'float', 6.0, 0.0, 1000.0),
        ('Glitch', 'float', 0.0, 0.0, 1.0, 'Horizontal slices that jump out and drop out'),
        ('Color 2', 'color', (0.08, 0.6, 1.0), None, None, 'Second colour, mixed in from the bottom up'),
        ('Gradient', 'float', 0.0, 0.0, 1.0, 'Bottom-to-top blend from Color 2 to Color')],
        desc='Spin-off of Holo Tool / CRT Monitor / Screen It: fresnel hologram with moving scan lines and flicker. Progress mixes real -> hologram.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    wv = _world(nb, vec, size)
    _, _, z = nb.sep(wv)
    _, _, zn = nb.sep(vec)
    lines = nb.maprange(nb.fract(nb.sub(nb.mul(z, o['Line Density']), nb.mul(t, nb.mul(o['Line Speed'], o['Line Density'])))),
                        0.0, 0.22, 1.0, 0.0, 'SMOOTHSTEP')
    bar = nb.maprange(nb.absf(nb.sub(nb.fract(nb.sub(zn, nb.mul(t, 0.3))), 0.5)), 0.0, 0.06, 1.0, 0.0, 'SMOOTHSTEP')
    fl_n = nb.noise(nb.comb(nb.mul(t, 9.0), 0.0, 0.0), scale=1.0, detail=0.0)
    flick = nb.sub(1.0, nb.mul(o['Flicker'], nb.smooth(0.45, 0.75, fl_n.outputs['Fac'])))
    # glitch: slices of the height that flash bright or drop out for a few frames
    step = nb.floor(nb.mul(t, 10.0))
    sl = nb.white(nb.comb(nb.floor(nb.mul(zn, 24.0)), step, 3.7)).outputs['Value']
    jump = nb.mul(nb.math('GREATER_THAN', sl, nb.sub(1.0, nb.mul(o['Glitch'], 0.18))), o['Glitch'])
    drop = nb.mul(nb.math('LESS_THAN', sl, nb.mul(o['Glitch'], 0.12)), 1.0)
    rim = nb.pw(nb.layer_weight(0.3).outputs['Facing'], o['Rim'])
    wire = nb.mul(_wire(nb, 0.9), o['Wire'])
    grid = nb.mul(_grid_lines(nb, wv, o['Grid Scale'], 0.03), o['Grid'])
    e = nb.mul(nb.add(nb.add(0.12, nb.mul(rim, 1.6)), nb.add(nb.add(nb.mul(lines, 0.5), nb.mul(bar, 1.2)),
                                                             nb.add(nb.mul(wire, 2.0), nb.mul(grid, 1.5)))),
               nb.mul(flick, o['Strength']))
    e = nb.mul(e, nb.add(1.0, nb.mul(jump, 2.5)))
    col = nb.mixc(o['Color'], o['Color 2'], nb.mul(nb.one_minus(zn), o['Gradient']))
    alpha = nb.mul(nb.clamp01(nb.add(o['Opacity'], nb.mul(rim, 0.5))), nb.one_minus(drop))
    holo = nb.mixs(nb.transparent(), nb.emission(col, e), alpha)
    _out(nb, gout, nb.mixs(sh, holo, prog))
    return g


# ---------------------------------------------------------------------------- glitch
def build_glitch(name='KFX_Glitch'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Rate', 'float', 12.0, 0.0, 120.0, 'Glitch changes per second'), ('Block Scale', 'float', 3.5, 0.0, 1000.0),
        ('Color A', 'color', (0.0, 0.9, 1.0)), ('Color B', 'color', (1.0, 0.04, 0.55)),
        ('Color C', 'color', (1.0, 1.0, 1.0), None, None, 'Third glitch colour (Mix C picks how often)'),
        ('Mix C', 'float', 0.0, 0.0, 1.0),
        ('Strength', 'float', 4.0, 0.0, 10000.0), ('Dropout', 'float', 0.35, 0.0, 1.0),
        ('Detail', 'float', 0.0, 0.0, 1.0, 'A second layer of fine blocks and broken scanlines'),
        ('RGB Split', 'float', 0.0, 0.0, 1.0, 'Colour fringes on the left / right edges of each block'),
        ('Scanlines', 'float', 0.0, 0.0, 1.0, 'Thin horizontal lines rolling over the glitched areas')],
        desc='Spin-off of CRT Monitor (Flicker) + Digital Desintegration: digital glitch blocks, bands and dropouts. Progress = intensity.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    step = nb.floor(nb.mul(t, o['Rate']))
    wv = _world(nb, vec, size)
    x, y, z = nb.sep(wv)

    def blocks(scale, seed):
        cx = nb.mul(x, scale)
        cell = nb.comb(nb.floor(cx), nb.floor(nb.mul(y, scale)), nb.floor(nb.mul(z, nb.mul(scale, 3.0))))
        w1 = nb.node('ShaderNodeTexWhiteNoise', noise_dimensions='4D')
        nb.inp(w1, 'Vector', cell)
        nb.inp(w1, 'W', nb.add(step, seed))
        return w1.outputs['Value'], w1.outputs['Color'], nb.fract(cx)

    r, rc, fx_ = blocks(o['Block Scale'], 0.0)
    r2, rc2, fx2 = blocks(nb.mul(o['Block Scale'], 4.0), 31.0)
    band_v = nb.comb(0.0, 0.0, nb.floor(nb.mul(z, 14.0)))
    w2 = nb.node('ShaderNodeTexWhiteNoise', noise_dimensions='4D')
    nb.inp(w2, 'Vector', band_v)
    nb.inp(w2, 'W', nb.add(step, 17.0))
    band = nb.mul(nb.math('GREATER_THAN', w2.outputs['Value'], 0.9), prog)
    b1 = nb.math('GREATER_THAN', r, nb.sub(1.0, nb.mul(prog, 0.3)))
    b2 = nb.mul(nb.math('GREATER_THAN', r2, nb.sub(1.0, nb.mul(prog, 0.22))), o['Detail'])
    gm = nb.clamp01(nb.add(nb.add(b1, b2), band))
    _, gsel, bsel = nb.sep(rc)
    col = nb.mixc(o['Color A'], o['Color B'], nb.math('GREATER_THAN', bsel, 0.5))
    col = nb.mixc(col, o['Color C'], nb.math('LESS_THAN', gsel, nb.mul(o['Mix C'], 0.6)))
    # RGB split: the left edge of a block in Color A, the right edge in Color B
    fx_any = nb.mixf(fx_, fx2, b2)
    left = nb.mul(nb.math('LESS_THAN', fx_any, nb.mul(o['RGB Split'], 0.22)), o['RGB Split'])
    right = nb.mul(nb.math('GREATER_THAN', fx_any, nb.sub(1.0, nb.mul(o['RGB Split'], 0.22))), o['RGB Split'])
    col = nb.mixc(nb.mixc(col, o['Color A'], left), o['Color B'], right)
    # scanlines rolling over the glitch
    sl = nb.maprange(nb.fract(nb.add(nb.mul(z, 90.0), nb.mul(t, 3.0))), 0.0, 0.5, 1.0, 0.0, 'SMOOTHSTEP')
    lum = nb.sub(1.0, nb.mul(nb.mul(sl, o['Scanlines']), 0.8))
    em = nb.emission(col, nb.mul(o['Strength'], lum))
    drop = nb.mul(nb.math('LESS_THAN', r, nb.mul(o['Dropout'], nb.mul(prog, 0.25))), 1.0)
    out1 = nb.mixs(sh, em, gm)
    _out(nb, gout, nb.mixs(out1, nb.transparent(), drop))
    return g
