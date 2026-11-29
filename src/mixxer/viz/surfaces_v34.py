"""v34 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS):

  EYE_REAL  a real eye on the Fibre Eye's eyeball (round 7 on The Eye: "variants that are more real life eye
            looking"): a wet white ('MX Sclera') going pink toward the back, fine red veins ('MX Vein Color', as many
            as 'MX Veins', reaching toward the iris as far as 'MX Vein Reach' (v36), flaring on the kick by
            'MX Vein Glow' - bloodshot on the hits); an iris of radial fibres in
            two colours - 'MX Collarette' round the pupil, 'MX Iris' out to the rim - with dark crypts, a dark limbal
            ring ('MX Limbal') and the pupil's dark ruff; the pupil black on the ball itself (the flat pupil disc (3)
            hidden, so the highlight runs on across it unbroken); a clear wet coat over it all ('MX Wet');
            the Fibre Eye's glowing fibres (0) only a faint sheen of the iris colour (x mx_glow x 'MX Glow')
"""
from . import surfaces
from .surfaces import _T, _core, _new, _rgb, _value
from .surfaces_v33b import _P, _done, _sel, _self


def eye_real(name, palette='STEEL', glow=1.0):
    m = _new(name, 'EYE_REAL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=2.2, fade=0.0, rough=0.3)
    k = c['knobs']
    P = _P(t)
    sclera = _rgb(t, 'MX Sclera', '#e4dbcf', P.loc())
    pink = _rgb(t, 'MX Sclera Pink', '#d9a99a', P.loc())
    vein = _rgb(t, 'MX Vein Color', '#a3141a', P.loc())
    iris = _rgb(t, 'MX Iris', '#3f6f9e', P.loc())
    collar = _rgb(t, 'MX Collarette', '#9a6a2e', P.loc())
    limbal = _rgb(t, 'MX Limbal', '#18202a', P.loc())
    vglow = _value(t, 'MX Vein Glow', 0.0, P.loc())
    veins_k = _value(t, 'MX Veins', 0.6, P.loc())
    reach = _value(t, 'MX Vein Reach', 0.0, P.loc())        # (v36, round 9: "shouldnt the veins still go up a bit
    #                                                         further?" - 0 as before, 1 right up to the iris)
    wet = _value(t, 'MX Wet', 1.0, P.loc())
    part, gl, kick = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_kick')
    ir, pr = P.attr('mx_iris'), P.attr('mx_pupil')
    qv = P.vattr('mx_q')
    qx, qy, qz = P.sep(qv)
    r = P.m('SQRT', P.madd(qx, qx, P.m('MULTIPLY', qz, qz)))
    front = P.m('LESS_THAN', qy, 0.0)
    # (the iris in polar terms: rn 0 at the pupil's edge .. 1 at the rim; the angle as its cosine and sine, no seam)
    rn = P.m('DIVIDE', P.m('SUBTRACT', r, pr), P.m('MAXIMUM', P.m('SUBTRACT', ir, pr), 0.001), clamp=True)
    rs = P.m('MAXIMUM', r, 0.0001)
    cs, sn = P.m('DIVIDE', qx, rs), P.m('DIVIDE', qz, rs)

    def polar(ka, kr):
        return P.comb(P.m('MULTIPLY', cs, ka), P.m('MULTIPLY', sn, ka), P.m('MULTIPLY', rn, kr))
    fib = P.noise(polar(26.0, 2.2), 1.0, detail=6.0, distortion=0.4)          # (the fibres: fast round, slow out)
    fine = P.noise(polar(80.0, 6.0), 1.0, detail=3.0)
    vo = P.node('ShaderNodeTexVoronoi', feature='F1')
    t.link(polar(8.0, 3.2), vo.inputs['Vector'])
    vo.inputs['Scale'].default_value = 1.0
    vc = P.sep(vo.outputs['Color'])[0]
    crypt = P.m('MULTIPLY', P.m('SUBTRACT', 1.0, P.ss(vo.outputs['Distance'], 0.06, 0.2)),
                P.m('MULTIPLY', P.m('LESS_THAN', vc, 0.32), P.m('MULTIPLY', P.ss(rn, 0.25, 0.4),
                                                                 P.m('SUBTRACT', 1.0, P.ss(rn, 0.7, 0.85)))))
    icol = P.mix(P.ss(rn, 0.2, 0.46), collar, iris)
    icol = P.mix(1.0, icol, P.comb(*([P.madd(fib, 1.1, 0.42)] * 3)), blend='MULTIPLY')
    icol = P.mix(P.m('MULTIPLY', P.ss(fine, 0.55, 0.75), 0.35), icol, (0.85, 0.82, 0.76, 1.0))
    icol = P.mix(P.m('MULTIPLY', crypt, 0.75), icol, (0.02, 0.02, 0.025, 1.0))
    icol = P.mix(P.ss(rn, 0.8, 1.0), icol, limbal)
    icol = P.mix(P.m('SUBTRACT', 1.0, P.ss(rn, 0.0, 0.06)), icol, (0.015, 0.012, 0.01, 1.0))
    # (the white: pinker toward the back, fine veins - ridges of a noise - mostly toward the edges)
    nz = P.node('ShaderNodeTexNoise')
    t.link(qv, nz.inputs['Vector'])
    nz.inputs['Scale'].default_value = 6.0
    nz.inputs['Detail'].default_value = 9.0
    nz.inputs['Distortion'].default_value = 1.4
    ridge = P.m('SUBTRACT', 1.0, P.m('ABSOLUTE', P.madd(nz.outputs['Fac'], 2.0, -1.0)))
    edge = P.ss(qy, P.madd(reach, -0.07, -0.9), P.madd(reach, -0.6, -0.2))
    vl = P.m('MULTIPLY', P.ss(ridge, P.m('SUBTRACT', 0.985, P.m('MULTIPLY', veins_k, 0.05)), 0.993), edge)
    # (v37, round 10 on Bloodshot Raw: "is it possible to make these veins more realistic? right now it looks not
    # quite right" - MX Vein Style 1: the conjunctiva's vessels instead of a noise's ridges - a few thick trunks
    # running in from the back toward the iris, wandering, splitting into thinner branches and fine capillaries as
    # they go and thinning out before the limbus; soft-edged (they lie under the surface), dark at their cores, the
    # white flushed pink round them)
    style = _value(t, 'MX Vein Style', 0.0, P.loc())
    wv = P.node('ShaderNodeTexNoise')                       # (the wander: a slow noise bending them all)
    t.link(qv, wv.inputs['Vector'])
    wv.inputs['Scale'].default_value = 1.6
    wv.inputs['Detail'].default_value = 2.0
    wx, wy_, _wz = P.sep(wv.outputs['Color'])
    taper = P.ss(qy, P.madd(reach, -0.12, -0.86), -0.15)    # (0 at the limbus .. 1 at the back)

    def vessels(around, along, width, warp, off):
        co = P.comb(P.madd(cs, around, P.m('MULTIPLY', P.m('SUBTRACT', wx, 0.5), warp)),
                    P.madd(sn, around, P.m('MULTIPLY', P.m('SUBTRACT', wy_, 0.5), warp)),
                    P.madd(qy, along, off))
        n_ = P.noise(co, 1.0, detail=2.0, distortion=0.15)
        rg = P.m('SUBTRACT', 1.0, P.m('ABSOLUTE', P.madd(n_, 2.0, -1.0)))
        w_ = P.m('MULTIPLY', width, P.madd(taper, 0.75, 0.25))
        return P.ss(rg, P.m('SUBTRACT', 1.0, w_), P.m('SUBTRACT', 1.0, P.m('MULTIPLY', w_, 0.3)))
    trunks = vessels(4.5, 1.6, 0.11, 2.2, 0.0)
    halo = P.m('MULTIPLY', vessels(4.5, 1.6, 0.34, 2.2, 0.0), 0.3)  # (the red seeping round the trunks)
    branches = P.m('MULTIPLY', vessels(10.0, 3.2, 0.045, 3.0, 7.3), P.ss(P.noise(qv, 3.0, detail=1.0), 0.42, 0.6))
    caps = P.m('MULTIPLY', vessels(23.0, 7.0, 0.03, 4.0, 13.1), P.ss(P.noise(qv, 5.0, detail=1.0), 0.48, 0.66))
    vr = P.m('MAXIMUM', P.m('MAXIMUM', P.m('MAXIMUM', trunks, halo), P.m('MULTIPLY', branches,
                                                                        P.madd(taper, 0.3, 0.6))),
             P.m('MULTIPLY', caps, P.madd(veins_k, 0.5, 0.2)))
    vr = P.m('MULTIPLY', P.m('MULTIPLY', vr, P.ss(qy, P.madd(reach, -0.1, -0.88), P.madd(reach, -0.35, -0.45))),
             P.madd(veins_k, 0.5, 0.5))
    flush = P.m('MULTIPLY', P.m('MULTIPLY', P.ss(P.noise(qv, 2.2, detail=2.0), 0.4, 0.75), taper),
                P.m('MULTIPLY', veins_k, 0.45))
    white = P.mix(P.m('MULTIPLY', P.ss(qy, -0.6, 0.2), 0.8), sclera, pink)
    white_v = P.mix(P.m('MULTIPLY', flush, style), white, pink)
    white_v = P.mix(P.m('MULTIPLY', P.m('MULTIPLY', vr, 0.9), style), white_v,
                    P.mix(P.m('MULTIPLY', trunks, 0.3), vein, (0.3, 0.02, 0.03, 1.0)))
    white = P.mix(P.m('MULTIPLY', P.m('MULTIPLY', vl, 0.9), P.m('SUBTRACT', 1.0, style)), white_v, vein)
    vl = P.madd(style, P.m('SUBTRACT', vr, vl), vl)        # (their glow, with Vein Glow, from the style's veins)
    in_iris = P.m('MULTIPLY', P.m('SUBTRACT', 1.0, P.ss(r, P.m('SUBTRACT', ir, 0.008), P.m('ADD', ir, 0.008))), front)
    shade = P.m('MULTIPLY', P.m('MULTIPLY', P.ss(r, P.m('SUBTRACT', ir, 0.0), P.m('ADD', ir, 0.06)),
                                P.m('SUBTRACT', 1.0, P.ss(r, P.m('ADD', ir, 0.06), P.m('ADD', ir, 0.16)))), front)
    base = P.mix(in_iris, white, icol)
    base = P.mix(P.m('MULTIPLY', shade, 0.35), base, (0.4, 0.33, 0.3, 1.0))   # (the white shadowed round the iris)
    base = _sel(P, part, [(0, (0.0, 0.0, 0.0, 1.0)), (3, (0.0, 0.0, 0.0, 1.0))], base)
    sv = P.m('MULTIPLY', P.m('MULTIPLY', vl, P.madd(kick, 1.0, 0.1)), P.m('MULTIPLY', vglow, 1.0))
    sf = P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.15)
    s = _self(P, part, [(0, sf), (1, sv)], 0.0)
    ecol = P.mix(P.cmp(part, 1), iris, vein)
    rough = _self(P, part, [(1, P.madd(wet, -0.25, 0.35)), (3, 0.03)], k['MX Roughness'])
    coat = _self(P, part, [(1, wet), (3, 1.0)], 0.0)
    b = P.bsdf(base, rough, ecol, s, coat=coat, spec=0.6)
    # (the Fibre Eye's flat pupil disc (3) hidden: it pokes out through the curved ball and cut the highlight with a
    # dark arc whenever the pupil opened under it - the ball's own black pupil shows, under one wet coat)
    t.link(P.m('SUBTRACT', 1.0, P.cmp(part, 3)), b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    _done(m, palette)
    try:
        m.use_transparent_shadow = True          # (nor its shadow: the disc's rim shadowed a thin dark arc too)
    except AttributeError:
        pass
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('EYE_REAL', eye_real, 'Real Eye', 'A real eye on the Fibre Eye: a wet veined white, an iris of radial fibres '
                                           'in two colours with crypts and a dark limbal ring, the pupil black, the '
                                           'veins flaring on the kick'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Sclera Pink', 'Eye White Edge'), ('MX Collarette', 'Iris Inner'), ('MX Limbal', 'Limbal Ring')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX Veins', 'Veins'), ('MX Vein Reach', 'Vein Reach'), ('MX Vein Style', 'Real Vessels')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
