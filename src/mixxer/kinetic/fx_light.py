"""
kinetic.fx_light - light and colour effect groups: colour-shift paint, strobe lenses, caustic wash, LED skin,
thin-film iridescence (Sanctus spin-offs).
"""
import math

from .fxlib import (BASE_IN, _io, _world, _out, _dominant_uv, _from_uv, _gauss, _rand1, new_group, time_value)


# ---------------------------------------------------------------------------- colour shift
def build_color_shift(name='KFX_ColorShift'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Speed', 'float', 0.12, -100.0, 100.0, 'Colour cycles per second'), ('Spread', 'float', 0.6, 0.0, 10.0),
        ('Direction', 'vector', (1.0, 0.0, 0.0), None, None, 'Which way the colour waves roll (machine space)'),
        ('Use Colors', 'float', 0.0, 0.0, 1.0, '0 = rainbow hue wheel, 1 = the three colours below'),
        ('Color 1', 'color', (0.0, 0.55, 0.65)), ('Color 2', 'color', (0.9, 0.35, 0.02)),
        ('Color 3', 'color', (0.35, 0.05, 0.6)),
        ('Saturation', 'float', 0.9, 0.0, 1.0), ('Value', 'float', 0.6, 0.0, 1.0), ('Flip', 'float', 0.25, 0.0, 1.0),
        ('Coat', 'float', 1.0, 0.0, 1.0), ('Metallic', 'float', 0.55, 0.0, 1.0)],
        desc='Spin-off of LED Hue Gradient / LED Spectrum / Iridescent: chameleon paint whose colour rolls along the '
             'machine in waves - rainbow or your own three colours. Progress fades it in.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    along = nb.vmath('DOT_PRODUCT', vec, nb.vmath('NORMALIZE', o['Direction']))
    facing = nb.layer_weight(0.4).outputs['Facing']
    ph = nb.fract(nb.add(nb.add(nb.mul(t, o['Speed']), nb.mul(along, o['Spread'])), nb.mul(facing, o['Flip'])))
    cc = nb.node('ShaderNodeCombineColor', mode='HSV')
    nb.inp(cc, 0, ph)
    nb.inp(cc, 1, o['Saturation'])
    nb.inp(cc, 2, o['Value'])
    seg = nb.mul(ph, 3.0)
    w1 = nb.smooth(0.0, 1.0, seg)
    w2 = nb.smooth(1.0, 2.0, seg)
    w3 = nb.smooth(2.0, 3.0, seg)
    pal = nb.mixc(nb.mixc(nb.mixc(o['Color 1'], o['Color 2'], w1), o['Color 3'], w2), o['Color 1'], w3)
    col = nb.mixc(cc.outputs[0], pal, o['Use Colors'])
    flakes = nb.white(nb.vmath('SCALE', _world(nb, vec, size), scale=900.0)).outputs['Value']
    paint = nb.principled(base=col, metal=o['Metallic'], rough=nb.lerp(0.18, 0.4, flakes), coat=o['Coat'], coat_rough=0.03)
    _out(nb, gout, nb.mixs(sh, paint, prog))
    return g


# ---------------------------------------------------------------------------- strobe
def build_strobe(name='KFX_Strobe'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Color', 'color', (1.0, 0.42, 0.02)), ('Strength', 'float', 80.0, 0.0, 100000.0),
        ('Pattern', 'int', 1, 0, 3, '0 pulse, 1 double flash, 2 rotating beacon, 3 failing'),
        ('Rate', 'float', 1.2, 0.0, 100.0, 'Cycles per second'), ('Phase', 'float', 0.0, -100.0, 100.0)],
        desc='Spin-off of LED Pulse / LED Failing: beacon and warning-light patterns for lenses. Progress switches it on.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = nb.add(time_value(nb), nb.div(o['Phase'], nb.mx(o['Rate'], 1e-3)))
    ph = nb.fract(nb.mul(t, o['Rate']))
    pulse = nb.pw(nb.add(0.5, nb.mul(0.5, nb.sin(nb.mul(ph, 2 * math.pi)))), 3.0)
    f1 = nb.mul(nb.math('LESS_THAN', ph, 0.07), 1.0)
    f2 = nb.mul(nb.math('GREATER_THAN', ph, 0.15), nb.math('LESS_THAN', ph, 0.22))
    dbl = nb.mx(f1, f2)
    tc = nb.node('ShaderNodeTexCoord')
    gx, gy, _ = nb.sep(tc.outputs['Generated'])
    ang = nb.div(nb.math('ARCTAN2', nb.sub(gy, 0.5), nb.sub(gx, 0.5)), 2 * math.pi)
    beam = nb.smooth(0.82, 1.0, nb.math('COSINE', nb.mul(nb.sub(ang, ph), 2 * math.pi)))
    fn = nb.noise(nb.comb(nb.mul(t, 7.0), 3.1, 0.0), scale=1.0, detail=1.0).outputs['Fac']
    fail = nb.mul(nb.smooth(0.42, 0.48, fn), nb.smooth(0.25, 0.35, nb.noise(nb.comb(nb.mul(t, 1.3), 7.7, 0.0), scale=1.0).outputs['Fac']))
    sel = nb.add(nb.add(nb.mul(pulse, nb.math('COMPARE', o['Pattern'], 0.0, 0.1)), nb.mul(dbl, nb.math('COMPARE', o['Pattern'], 1.0, 0.1))),
                 nb.add(nb.mul(beam, nb.math('COMPARE', o['Pattern'], 2.0, 0.1)), nb.mul(fail, nb.math('COMPARE', o['Pattern'], 3.0, 0.1))))
    _out(nb, gout, nb.adds(sh, nb.emission(o['Color'], nb.mul(nb.mul(sel, o['Strength']), prog))))
    return g


# ---------------------------------------------------------------------------- caustic wash
def build_caustic_wash(name='KFX_CausticWash'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Color', 'color', (0.2, 0.75, 1.0)), ('Strength', 'float', 0.7, 0.0, 1000.0),
        ('Scale', 'float', 2.2, 0.0, 1000.0), ('Speed', 'float', 0.6, 0.0, 100.0),
        ('Line Width', 'float', 0.018, 0.0, 1.0, 'Caustic line width (distance to the cell edge)'),
        ('Top Light', 'float', 0.65, 0.0, 1.0, 'How much more the caustics light faces that look up'),
        ('Variation', 'float', 0.7, 0.0, 1.0, 'Patchy brightness (0 = even everywhere)'),
        ('Loop', 'float', 3.75, 0.1, 1000.0, 'Seconds until the pattern repeats (90 frames = 3.75 s)'),
        ('Shape', 'float', 0.0, 0.0, 1.0, '0 = caustic net of lines, 1 = soft dappled spots (light through leaves)'),
        ('Stretch', 'vector', (1.0, 1.0, 0.6), None, None, 'Scales the pattern per axis (1, 1, 0.3 = long ripples)'),
        ('Sharpness', 'float', 1.6, 0.2, 8.0, 'Higher = thinner, crisper lines'),
        ('Color 2', 'color', (0.2, 0.75, 1.0), None, None, 'Colour low down (blends to Color at the top)'),
        ('Depth Tint', 'float', 0.0, 0.0, 1.0, 'How much Color 2 takes over towards the ground')],
        desc='Spin-off of Caustics / Caustics Texture: underwater light caustics (or dappled light) washing over the '
             'machine; loops seamlessly.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    ph = nb.fract(nb.div(t, o['Loop']))
    wv = nb.vmath('MULTIPLY', _world(nb, vec, size), o['Stretch'])
    span = nb.mul(o['Loop'], o['Speed'])

    def layer(w, scale, width):
        v = nb.voronoi(wv, scale=scale, feature='DISTANCE_TO_EDGE', w=w).outputs['Distance']
        core_ = nb.pw(nb.maprange(v, 0.0, width, 1.0, 0.0, 'SMOOTHSTEP'), o['Sharpness'])
        halo = nb.pw(nb.maprange(v, 0.0, nb.mul(width, 4.0), 1.0, 0.0, 'SMOOTHSTEP'), 3.0)
        net = nb.add(core_, nb.mul(halo, 0.3))
        f1 = nb.voronoi(wv, scale=nb.mul(scale, 0.6), feature='SMOOTH_F1', w=w).outputs['Distance']
        dapple = nb.pw(nb.maprange(f1, 0.0, 0.45, 1.0, 0.0, 'SMOOTHSTEP'), nb.mul(o['Sharpness'], 0.8))
        return nb.mixf(net, dapple, o['Shape'])

    def looped(scale, width):
        # two copies of the pattern a whole loop apart, cross-faded: frame 1 == frame 91
        return nb.lerp(layer(nb.mul(ph, span), scale, width), layer(nb.mul(nb.sub(ph, 1.0), span), scale, width), ph)

    c = nb.add(looped(o['Scale'], o['Line Width']), nb.mul(looped(nb.mul(o['Scale'], 1.9), nb.mul(o['Line Width'], 0.7)), 0.45))
    patch = nb.maprange(nb.noise(wv, scale=0.45, detail=2.0).outputs['Fac'], 0.35, 0.65, 0.0, 1.0, 'SMOOTHSTEP')
    var = nb.lerp(1.0, nb.add(0.25, nb.mul(patch, 0.75)), o['Variation'])
    _, _, nz = nb.sep(nb.geometry().outputs['Normal'])
    top = nb.lerp(1.0, nb.add(0.35, nb.mul(nb.mx(nz, 0.0), 0.65)), o['Top Light'])
    _, _, zn = nb.sep(vec)
    col = nb.mixc(o['Color'], o['Color 2'], nb.mul(nb.one_minus(zn), o['Depth Tint']))
    _out(nb, gout, nb.adds(sh, nb.emission(col, nb.mul(nb.mul(nb.mul(nb.mul(c, var), top), o['Strength']), prog))))
    return g


# ---------------------------------------------------------------------------- LED skin
LED_CELLS = [('dots', 'Dots', 'Round LEDs on a square grid'), ('hex', 'Hex', 'Hexagonal cells'),
             ('strips', 'Strips', 'LED strip segments in rows')]


def build_led_skin(name='KFX_LEDSkin', pattern='dots'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Cell Size', 'float', 0.035, 0.001, 10.0, 'LED pitch in metres'),
        ('Gap', 'float', 0.3, 0.0, 0.95, 'Housing between the LEDs (fraction of the pitch)'),
        ('Housing Color', 'color', (0.012, 0.012, 0.014)), ('Housing Roughness', 'float', 0.4, 0.0, 1.0),
        ('Lens Color', 'color', (0.05, 0.05, 0.06), None, None, 'An LED that is switched off'),
        ('Direction', 'vector', (1.0, 0.0, 0.0), None, None, 'Which way the light waves travel'),
        ('Wave Length', 'float', 1.2, 0.01, 1000.0, 'Metres between waves'),
        ('Wave Speed', 'float', 0.45, -100.0, 100.0, 'Waves per second'),
        ('Wave Shape', 'int', 1, 0, 3, '0 sine, 1 breathe, 2 heartbeat, 3 chase'),
        ('Twinkle', 'float', 0.2, 0.0, 1.0, 'Random per-LED timing and the odd LED blinking out'),
        ('Base Level', 'float', 0.1, 0.0, 1.0, 'Lowest brightness between waves')],
        desc="Gives an emissive material a real LED texture: a grid of LEDs in a dark housing, each lit by a travelling "
             "wave (sine, breathe, heartbeat, chase). Wrap it over a Sanctus LED material. Progress fades it in.")
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    wv = _world(nb, vec, size)
    u, v, w, sel = _dominant_uv(nb, wv)
    cs = o['Cell Size']
    U = nb.div(u, cs)
    V = nb.div(v, cs)
    r_on = nb.mul(0.5, nb.one_minus(o['Gap']))
    if pattern == 'hex':
        sy = math.sqrt(3.0)
        ax_ = nb.sub(nb.math('FLOORED_MODULO', U, 1.0), 0.5)
        ay_ = nb.sub(nb.math('FLOORED_MODULO', V, sy), sy / 2)
        bx_ = nb.sub(nb.math('FLOORED_MODULO', nb.sub(U, 0.5), 1.0), 0.5)
        by_ = nb.sub(nb.math('FLOORED_MODULO', nb.sub(V, sy / 2), sy), sy / 2)
        da = nb.add(nb.mul(ax_, ax_), nb.mul(ay_, ay_))
        db = nb.add(nb.mul(bx_, bx_), nb.mul(by_, by_))
        use_a = nb.math('LESS_THAN', da, db)
        gx = nb.mixf(bx_, ax_, use_a)
        gy = nb.mixf(by_, ay_, use_a)
        hd = nb.mx(nb.add(nb.mul(nb.absf(gx), 0.5), nb.mul(nb.absf(gy), sy / 2)), nb.absf(gx))
        mask = nb.maprange(hd, nb.sub(r_on, 0.03), nb.add(r_on, 0.03), 1.0, 0.0, 'SMOOTHSTEP')
        cu, cv = nb.sub(U, gx), nb.sub(V, gy)
        uc, vc = nb.mul(cu, cs), nb.mul(cv, cs)
        cid = nb.comb(nb.floor(nb.mul(cu, 2.0)), nb.floor(nb.mul(cv, 2.0)), nb.floor(nb.mul(w, 7.0)))
    elif pattern == 'strips':
        seg = 3.0
        cu = nb.floor(nb.div(U, seg))
        cv = nb.floor(V)
        fu = nb.sub(nb.sub(nb.div(U, seg), cu), 0.5)
        fv = nb.sub(nb.sub(V, cv), 0.5)
        mu = nb.maprange(nb.absf(fu), nb.sub(0.5, nb.add(nb.mul(o['Gap'], 0.12), 0.02)), nb.sub(0.5, nb.mul(o['Gap'], 0.12)), 1.0, 0.0, 'SMOOTHSTEP')
        mv = nb.maprange(nb.absf(fv), nb.sub(r_on, 0.04), nb.add(r_on, 0.04), 1.0, 0.0, 'SMOOTHSTEP')
        mask = nb.mul(mu, mv)
        uc = nb.mul(nb.mul(nb.add(cu, 0.5), seg), cs)
        vc = nb.mul(nb.add(cv, 0.5), cs)
        cid = nb.comb(cu, cv, nb.floor(nb.mul(w, 7.0)))
    else:
        cu = nb.floor(U)
        cv = nb.floor(V)
        fu = nb.sub(nb.sub(U, cu), 0.5)
        fv = nb.sub(nb.sub(V, cv), 0.5)
        dd = nb.math('SQRT', nb.add(nb.mul(fu, fu), nb.mul(fv, fv)))
        mask = nb.maprange(dd, nb.sub(r_on, 0.04), nb.add(r_on, 0.04), 1.0, 0.0, 'SMOOTHSTEP')
        uc = nb.mul(nb.add(cu, 0.5), cs)
        vc = nb.mul(nb.add(cv, 0.5), cs)
        cid = nb.comb(cu, cv, nb.floor(nb.mul(w, 7.0)))
    rnd = _rand1(nb, cid)
    centre = _from_uv(nb, uc, vc, w, sel)
    along = nb.vmath('DOT_PRODUCT', centre, nb.vmath('NORMALIZE', o['Direction']))
    x = nb.fract(nb.add(nb.sub(nb.div(along, o['Wave Length']), nb.mul(t, o['Wave Speed'])), nb.mul(rnd, nb.mul(o['Twinkle'], 0.5))))
    w_sine = nb.add(0.5, nb.mul(0.5, nb.math('COSINE', nb.mul(x, 2 * math.pi))))
    w_breathe = nb.pw(nb.sub(0.5, nb.mul(0.5, nb.math('COSINE', nb.mul(x, 2 * math.pi)))), 2.0)
    w_heart = nb.clamp01(nb.add(_gauss(nb, x, 0.12, 0.045), nb.mul(_gauss(nb, x, 0.3, 0.055), 0.65)))
    w_chase = nb.pw(nb.one_minus(x), 6.0)
    shape = o['Wave Shape']
    wave = nb.add(nb.add(nb.mul(w_sine, nb.math('COMPARE', shape, 0.0, 0.1)), nb.mul(w_breathe, nb.math('COMPARE', shape, 1.0, 0.1))),
                  nb.add(nb.mul(w_heart, nb.math('COMPARE', shape, 2.0, 0.1)), nb.mul(w_chase, nb.math('COMPARE', shape, 3.0, 0.1))))
    blink = nb.white(nb.vmath('ADD', cid, nb.comb(nb.floor(nb.mul(t, 6.0)), 0.0, 0.0))).outputs['Value']
    out_led = nb.mul(nb.math('GREATER_THAN', blink, 0.985), nb.math('GREATER_THAN', o['Twinkle'], 0.001))
    lit = nb.mul(nb.add(o['Base Level'], nb.mul(nb.one_minus(o['Base Level']), wave)), nb.one_minus(out_led))
    lens_off = nb.principled(base=o['Lens Color'], rough=0.15, spec=0.5)
    cell_sh = nb.mixs(lens_off, sh, lit)
    hb = nb.bump(mask, strength=0.25, distance=nb.mul(cs, 0.05))
    housing = nb.principled(base=o['Housing Color'], rough=o['Housing Roughness'], metal=0.2, normal=hb)
    skin = nb.mixs(housing, cell_sh, mask)
    _out(nb, gout, nb.mixs(sh, skin, prog))
    return g


# ---------------------------------------------------------------------------- thin film
def build_thin_film(name='KFX_ThinFilm'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Base Color', 'color', (0.03, 0.03, 0.035)), ('Metallic', 'float', 1.0, 0.0, 1.0),
        ('Roughness', 'float', 0.16, 0.0, 1.0),
        ('Thickness', 'float', 420.0, 0.0, 100000.0, 'Film thickness in nanometres (sets the colours)'),
        ('Variation', 'float', 260.0, 0.0, 100000.0, 'How much the thickness wanders over the surface (nm)'),
        ('Variation Scale', 'float', 1.2, 0.0, 1000.0), ('Film IOR', 'float', 1.45, 1.0, 3.0),
        ('Detail', 'float', 0.4, 0.0, 1.0, 'Finer swirls in the film')],
        desc='Light-driven iridescence: a real thin-film coat (Principled Thin Film). The colours come from the angle '
             'between the lights, the surface and the camera - move a light or the camera and they shift; no time '
             'animation. Progress fades it in.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    n1 = nb.noise(wv, scale=o['Variation Scale'], detail=3.0, rough=0.55).outputs['Fac']
    n2 = nb.noise(wv, scale=nb.mul(o['Variation Scale'], 6.0), detail=4.0, rough=0.6, distortion=0.6).outputs['Fac']
    th = nb.add(o['Thickness'], nb.mul(nb.add(nb.mul(nb.sub(n1, 0.5), 2.0), nb.mul(nb.sub(n2, 0.5), o['Detail'])), o['Variation']))
    p = nb.principled(base=o['Base Color'], metal=o['Metallic'], rough=o['Roughness'], film=nb.mx(th, 0.0))
    pn = p.node
    nb.inp(pn, 'Thin Film IOR', o['Film IOR'])
    _out(nb, gout, nb.mixs(sh, p, prog))
    return g
