"""
kinetic.fx_weather - weathering effect groups: rust, paint peel, mud, wet, heat, overgrowth (Sanctus spin-offs).

All of them work in machine space, so one noise field covers every part of the machine coherently, and all of them
grow with Progress (0 = clean, 1 = fully weathered).
"""
from .fxlib import (BASE_IN, _io, _world, _sweep, _front, _jitter, _behind, _crevice, _out, new_group, time_value)


# ---------------------------------------------------------------------------- rust
def build_rust_over(name='KFX_RustOver'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Rust Dark', 'color', (0.085, 0.028, 0.012)), ('Rust Light', 'color', (0.40, 0.125, 0.035)),
        ('Rust Orange', 'color', (0.58, 0.20, 0.035), None, None, 'Fresh rust bloom at the growing edge'),
        ('Tarnish', 'color', (0.16, 0.145, 0.13), None, None, 'Dull film that comes before the rust'),
        ('Rust Roughness', 'float', 0.88, 0.0, 1.0), ('Scale', 'float', 2.5, 0.0, 1000.0),
        ('Ground Bias', 'float', 0.45, 0.0, 5.0), ('Crevice Bias', 'float', 0.45, 0.0, 5.0),
        ('Spots', 'float', 0.5, 0.0, 2.0, 'Rust starts as spots that grow and merge'),
        ('Streaks', 'float', 0.6, 0.0, 2.0, 'Rust stains running down below rusty areas'),
        ('Softness', 'float', 0.12, 0.005, 1.0, 'Width of the rust front: bigger = smoother, more gradual'),
        ('Bump', 'float', 0.35, 0.0, 10.0),
        ('Spot Variety', 'float', 0.0, 0.0, 1.0, 'Only some cells start a spot, at different sizes (0 = one even '
                                                  'spot per cell)'),
        ('Grain', 'float', 0.0, 0.0, 2.0, 'Fine pitting and flakes inside the rust, for close-ups')],
        desc='Spin-off of Rusty Metal (Rust Progress) / Smart Metal v3: tarnish, spots, then rust spreading from the '
             'ground and the crevices, with stains running down.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    x, y, z = nb.sep(wv)
    _, _, zn = nb.sep(vec)
    _, _, hz = nb.sep(size)
    n1 = nb.noise(wv, scale=o['Scale'], detail=6.0, rough=0.62).outputs['Fac']
    n2 = nb.noise(wv, scale=nb.mul(o['Scale'], 7.0), detail=4.0, rough=0.6).outputs['Fac']
    vor = nb.voronoi(wv, scale=nb.mul(o['Scale'], 3.0), feature='F1')
    vs = vor.outputs['Distance']
    # Spot Variety: a random radius per cell, and some cells start no spot at all (0 keeps one even spot per cell)
    r1, r2, _ = nb.sep(vor.outputs['Color'])
    radius = nb.mul(0.45, nb.lerp(1.0, nb.add(0.35, nb.mul(r1, 1.1)), o['Spot Variety']))
    keep = nb.lerp(1.0, nb.smooth(0.3, 0.6, r2), o['Spot Variety'])
    spot = nb.mul(nb.mul(nb.maprange(vs, 0.0, radius, 1.0, 0.0, 'SMOOTHSTEP'), nb.mul(o['Spots'], 0.45)), keep)
    base = nb.add(nb.mul(nb.one_minus(zn), o['Ground Bias']), nb.mul(_crevice(nb, 0.25), o['Crevice Bias']))
    field = nb.add(nb.add(nb.add(nb.mul(n1, 0.7), nb.mul(n2, 0.12)), spot), base)
    # the threshold sweeps the field's real range (~0.25..1.2) evenly, so coverage grows steadily with Progress
    # (first spots at ~0.1, about half at 0.5) instead of jumping from clean to fully rusted in the middle third
    t = nb.lerp(1.15, 0.2, prog)
    soft = o['Softness']
    tarnish = nb.smooth(nb.add(t, 0.28), nb.add(nb.add(t, 0.28), nb.mul(soft, 2.5)), field)
    rust = nb.smooth(t, nb.add(t, soft), field)
    heavy = nb.smooth(nb.sub(t, 0.4), nb.add(nb.sub(t, 0.4), nb.mul(soft, 1.5)), field)
    # stains: rust a little higher up runs down in thin vertical streaks
    streak_n = nb.noise(nb.comb(nb.mul(x, 24.0), nb.mul(y, 24.0), nb.mul(z, 1.3)), scale=1.0, detail=2.0).outputs['Fac']
    sn = nb.smooth(0.42, 0.68, streak_n)
    src = None
    for d, k in ((0.12, 1.0), (0.3, 0.75), (0.55, 0.45)):
        wvd = nb.vmath('ADD', wv, (0.0, 0.0, d))
        nd = nb.noise(wvd, scale=o['Scale'], detail=4.0, rough=0.62).outputs['Fac']
        fd = nb.add(nb.add(nb.mul(nd, 0.7), nb.mul(nb.one_minus(nb.add(zn, nb.div(d, nb.mx(hz, 0.1)))), o['Ground Bias'])), 0.06)
        rd = nb.mul(nb.smooth(t, nb.add(t, soft), fd), k)
        src = rd if src is None else nb.mx(src, rd)
    stain = nb.mul(nb.mul(nb.mul(src, sn), o['Streaks']), nb.one_minus(rust))
    col = nb.mixc(o['Rust Orange'], o['Rust Light'], nb.smooth(0.3, 0.7, n2))
    col = nb.mixc(col, o['Rust Dark'], nb.clamp01(nb.add(nb.mul(heavy, 0.8), nb.mul(nb.smooth(0.55, 0.8, n1), 0.25))))
    # Grain: fine pits and flakes inside the rust (0 = off)
    gr = nb.noise(wv, scale=nb.mul(o['Scale'], 38.0), detail=3.0, rough=0.7).outputs['Fac']
    col = nb.mixc(col, o['Rust Dark'], nb.clamp01(nb.mul(nb.smooth(0.5, 0.72, gr), nb.mul(o['Grain'], 0.55))))
    col = nb.mixc(col, o['Rust Orange'], nb.clamp01(nb.mul(nb.smooth(0.6, 0.3, gr), nb.mul(o['Grain'], 0.25))))
    height = nb.add(nb.add(nb.mul(n2, rust), nb.mul(nb.mul(heavy, n1), 0.6)), nb.mul(nb.mul(gr, rust), nb.mul(o['Grain'], 0.6)))
    bmp = nb.bump(height, strength=o['Bump'], distance=0.01)
    rust_sh = nb.principled(base=col, rough=nb.lerp(0.6, o['Rust Roughness'], rust), metal=nb.lerp(0.25, 0.04, rust), normal=bmp)
    tarn_sh = nb.principled(base=o['Tarnish'], rough=0.62, metal=0.35)
    stain_sh = nb.principled(base=nb.mixc(o['Rust Light'], o['Rust Dark'], 0.45), rough=0.8, metal=0.1)
    out = nb.mixs(sh, tarn_sh, nb.mul(tarnish, 0.5))
    out = nb.mixs(out, stain_sh, nb.mul(stain, 0.75))
    _out(nb, gout, nb.mixs(out, rust_sh, rust))
    return g


# ---------------------------------------------------------------------------- paint peel
def build_paint_peel(name='KFX_PaintPeel'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Metal Color', 'color', (0.30, 0.31, 0.32)), ('Metal Roughness', 'float', 0.42, 0.0, 1.0),
        ('Scale', 'float', 2.6, 0.0, 1000.0), ('Edge Color', 'color', (0.025, 0.022, 0.02)),
        ('Edge Width', 'float', 0.035, 0.0, 1.0), ('Bump', 'float', 0.5, 0.0, 10.0),
        ('Rust Spots', 'float', 0.35, 0.0, 1.0)],
        desc='Spin-off of Painted Metal (Peel Progress): paint chips and peels away to bare steel.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    dist = nb.noise(wv, scale=nb.mul(o['Scale'], 2.0), detail=5.0, rough=0.6)
    warped = nb.vmath('ADD', wv, nb.vmath('SCALE', nb.vmath('SUBTRACT', dist.outputs['Color'], (0.5, 0.5, 0.5)), scale=0.35))
    vo = nb.voronoi(warped, scale=o['Scale'], feature='F1')
    n = nb.noise(wv, scale=nb.mul(o['Scale'], 3.0), detail=6.0, rough=0.65).outputs['Fac']
    field = nb.add(nb.add(nb.mul(nb.one_minus(vo.outputs['Distance']), 0.7), nb.mul(n, 0.45)),
                   nb.mul(_crevice(nb, 0.15), 0.25))
    t = nb.lerp(1.2, 0.35, prog)
    peeled = nb.smooth(t, nb.add(t, 0.015), field)
    ring = nb.mul(nb.maprange(nb.sub(t, field), 0.0, o['Edge Width'], 1.0, 0.0, 'SMOOTHSTEP'), nb.one_minus(peeled))
    rust = nb.smooth(0.55, 0.8, nb.noise(wv, scale=nb.mul(o['Scale'], 6.0), detail=4.0).outputs['Fac'])
    mcol = nb.mixc(o['Metal Color'], (0.22, 0.08, 0.02), nb.mul(rust, o['Rust Spots']))
    bmp = nb.bump(nb.mul(peeled, -1.0), strength=o['Bump'], distance=0.004)
    metal = nb.principled(base=mcol, metal=nb.lerp(1.0, 0.3, nb.mul(rust, o['Rust Spots'])),
                          rough=nb.lerp(o['Metal Roughness'], 0.85, nb.mul(rust, o['Rust Spots'])), normal=bmp)
    edge = nb.principled(base=o['Edge Color'], rough=0.65)
    paint = nb.mixs(sh, edge, nb.mul(ring, 0.85))
    _out(nb, gout, nb.mixs(paint, metal, peeled))
    return g


# ---------------------------------------------------------------------------- mud
def build_mud_rise(name='KFX_MudRise'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Mud Wet', 'color', (0.03, 0.019, 0.01)), ('Mud Dry', 'color', (0.16, 0.11, 0.07)),
        ('Height', 'float', 0.55, 0.0, 2.0, 'Fraction of the machine height the mud reaches at Progress 1'),
        ('Splatter', 'float', 0.6, 0.0, 2.0), ('Scale', 'float', 3.0, 0.0, 1000.0),
        ('Bump', 'float', 0.6, 0.0, 10.0),
        ('Drips', 'float', 0.6, 0.0, 2.0, 'Mud running down from the splatter'),
        ('Dry Crust', 'float', 0.5, 0.0, 1.0, 'Older mud low down dries lighter and cracks'),
        ('Grit', 'float', 0.5, 0.0, 2.0, 'Small stones and grit in the mud'),
        ('Gloss', 'float', 0.5, 0.0, 1.0, 'Shine on the fresh, wet mud'),
        ('Splash Shape', 'float', 0.0, 0.0, 1.0, '0 = round dots; 1 = irregular splashes with satellite droplets and '
                                                 'streaks flung upward'),
        ('Crack Detail', 'float', 0.0, 0.0, 1.0, 'Uneven cracks at two sizes, only in patches, with curling and missing '
                                                 'flakes and colour variation per flake'),
        ('Crack Sharpness', 'float', 0.0, 0.0, 1.0, '0 = soft, wandering cracks; 1 = straight, angular cracks with crisp '
                                                    'edges, jagged in detail, flakes tilted at their own angles'),
        ('Crack Flat', 'float', 0.0, 0.0, 1.0, '1 = cracks only on flat areas, none along edges, bends or curved panels '
                                               '(Bevel: Cycles; EEVEE cracks everywhere)'),
        ('Crack Edge', 'float', 0.05, 0.005, 1.0, 'How far from an edge or bend the cracks stay away (metres)'),
        ('Crack Amount', 'float', 1.0, 0.0, 1.0, 'How much of the dry crust cracks (1 = about half of it)')],
        desc='Spin-off of Dirt (Level / Wet Border): mud climbs the machine from the ground with splatter, drips, '
             'grit and a drying crust.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    x, y, zm = nb.sep(wv)
    _, _, hz = nb.sep(size)
    level = nb.mul(nb.mul(hz, o['Height']), prog)
    n = nb.noise(wv, scale=o['Scale'], detail=5.0, rough=0.6).outputs['Fac']
    line = nb.add(level, nb.mul(nb.sub(n, 0.5), nb.mul(0.4, prog)))
    mud = nb.maprange(zm, nb.sub(line, 0.015), nb.add(line, 0.015), 1.0, 0.0, 'SMOOTHSTEP')

    shape_k = o['Splash Shape']

    def splash_field(p, reach):
        # thrown mud: rounded blobs with slightly ragged edges (stretched a little upward, off the wheels), each its
        # own size; small droplets round each blob; and a fine spray of specks that thins out with height
        inv = nb.div(1.0, nb.mx(o['Scale'], 0.01))
        warp = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.noise(p, scale=nb.mul(o['Scale'], 6.0), detail=2.0).outputs['Color'],
                                          (0.5, 0.5, 0.5)), scale=nb.mul(inv, 0.22))
        pw = nb.vmath('ADD', p, warp)
        # splashes land in clumps (one throw = one clump), not evenly: a blotchy cluster field gates every layer
        clus = nb.smooth(0.42, 0.62, nb.noise(p, scale=nb.mul(o['Scale'], 1.4), detail=2.0).outputs['Fac'])
        big = nb.voronoi(nb.vmath('MULTIPLY', pw, (1.0, 1.0, 0.55)), scale=nb.mul(o['Scale'], 2.6), feature='F1')
        br, bg_, _ = nb.sep(big.outputs['Color'])
        rad = nb.add(0.12, nb.mul(br, 0.17))
        edge_n = nb.noise(p, scale=nb.mul(o['Scale'], 22.0), detail=2.0).outputs['Fac']
        bd = nb.add(big.outputs['Distance'], nb.mul(nb.sub(edge_n, 0.5), 0.06))
        present = nb.math('GREATER_THAN', bg_, nb.sub(1.0, nb.mul(nb.mul(reach, clus), 0.55)))
        blob = nb.mul(nb.maprange(bd, nb.mul(rad, 0.82), rad, 1.0, 0.0, 'SMOOTHSTEP'), present)
        sat = nb.voronoi(nb.vmath('MULTIPLY', pw, (1.0, 1.0, 0.6)), scale=nb.mul(o['Scale'], 10.0), feature='F1')
        sr, sg, _ = nb.sep(sat.outputs['Color'])
        srad = nb.add(0.08, nb.mul(sr, 0.15))
        sdots = nb.maprange(sat.outputs['Distance'], nb.mul(srad, 0.75), srad, 1.0, 0.0, 'SMOOTHSTEP')
        halo = nb.mul(nb.maprange(bd, rad, nb.mul(rad, 2.5), 1.0, 0.0), present)
        sats = nb.mul(nb.mul(sdots, halo), nb.math('GREATER_THAN', sg, 0.3))
        spr = nb.voronoi(p, scale=nb.mul(o['Scale'], 26.0), feature='F1')
        pr_, pg_, _ = nb.sep(spr.outputs['Color'])
        prad = nb.add(0.06, nb.mul(pr_, 0.16))
        spray = nb.maprange(spr.outputs['Distance'], nb.mul(prad, 0.7), prad, 1.0, 0.0, 'SMOOTHSTEP')
        spray = nb.mul(spray, nb.math('GREATER_THAN', pg_, nb.sub(1.0, nb.mul(nb.mul(reach, nb.add(0.2, nb.mul(clus, 0.8))), 0.6))))
        # large splats (round 4): rarer, 4-10 cm across, ragged at two scales, only fairly close to the mud line,
        # with their own ring of droplets - so the band reads as thrown mud, not as an even scatter of spots
        lg = nb.voronoi(nb.vmath('MULTIPLY', pw, (1.0, 1.0, 0.65)), scale=nb.mul(o['Scale'], 1.15), feature='F1')
        lr, lgc, _ = nb.sep(lg.outputs['Color'])
        lrad = nb.add(0.1, nb.mul(lr, 0.16))
        e1 = nb.noise(p, scale=nb.mul(o['Scale'], 9.0), detail=3.0).outputs['Fac']
        e2 = nb.noise(p, scale=nb.mul(o['Scale'], 30.0), detail=2.0).outputs['Fac']
        ld = nb.add(nb.add(lg.outputs['Distance'], nb.mul(nb.sub(e1, 0.5), 0.16)), nb.mul(nb.sub(e2, 0.5), 0.06))
        # dense right above the caked mud (more than half the cells near the line), none high up
        lpresent = nb.math('GREATER_THAN', lgc, nb.sub(1.0, nb.mul(nb.mul(nb.smooth(0.45, 1.0, reach), nb.add(0.35, nb.mul(clus, 0.65))), 0.6)))
        lb = nb.maprange(ld, nb.mul(lrad, 0.7), lrad, 1.0, 0.0, 'SMOOTHSTEP')
        lblob = nb.mul(lb, lpresent)
        # the darker rim a dried splash keeps where its grit settled (coffee-ring), only on the large splats
        lrim = nb.mul(nb.mul(nb.mul(lb, nb.one_minus(lb)), 4.0), lpresent)
        lhalo = nb.mul(nb.maprange(ld, lrad, nb.mul(lrad, 2.2), 1.0, 0.0), lpresent)
        sats = nb.mx(sats, nb.mul(nb.mul(sdots, lhalo), nb.math('GREATER_THAN', sg, 0.45)))
        # dense splatter right above the caked mud: thresholded fractal noise (irregular fragments of every size)
        # that covers about half the surface at the line and leaves only its peaks - small specks - higher up,
        # over a thin translucent dirt film fading upward: the gradient real thrown mud has
        fn = nb.noise(nb.vmath('MULTIPLY', pw, (1.0, 1.0, 0.6)), scale=nb.mul(o['Scale'], 4.0), detail=6.0, rough=0.7).outputs['Fac']
        r2 = nb.mul(reach, reach)
        thr = nb.lerp(0.8, 0.47, r2)
        dense = nb.mul(nb.maprange(fn, thr, nb.add(thr, 0.025), 0.0, 1.0, 'SMOOTHSTEP'), nb.add(0.6, nb.mul(clus, 0.4)))
        film = nb.mul(r2, nb.mul(nb.smooth(0.35, 0.75, nb.noise(p, scale=nb.mul(o['Scale'], 1.8), detail=5.0).outputs['Fac']), 0.45))
        drops = nb.mx(nb.mx(nb.mx(blob, lblob), sats), nb.mul(spray, 0.9))
        return nb.mx(nb.mx(drops, dense), film), lrim

    def splat_at(dz):
        p = wv if dz == 0 else nb.vmath('ADD', wv, (0.0, 0.0, dz))
        _, _, pz = nb.sep(p)
        vd = nb.voronoi(p, scale=nb.mul(o['Scale'], 7.0), feature='F1').outputs['Distance']
        dots = nb.maprange(vd, 0.06, 0.16, 1.0, 0.0, 'SMOOTHSTEP')
        top = nb.mul(nb.mul(o['Splatter'], 0.6), nb.add(level, 0.05))
        reach = nb.maprange(pz, line, nb.add(line, top), 1.0, 0.0, 'SMOOTHSTEP')
        # Splash Shape 1: the splash field already thins out with height (reach), so only fade it at the very top
        field, lrim = splash_field(p, reach)
        dots = nb.lerp(dots, field, shape_k)
        reach_k = nb.lerp(reach, nb.smooth(0.0, 0.25, reach), shape_k)
        return nb.mul(nb.mul(dots, reach_k), nb.smooth(0.0, 0.15, prog)), dots, nb.mul(lrim, reach_k)

    splat, dots, lrim = splat_at(0.0)
    # drips: a splat a little higher up runs down in a thin streak
    dn = nb.smooth(0.5, 0.66, nb.noise(nb.comb(nb.mul(x, 32.0), nb.mul(y, 32.0), nb.mul(zm, 1.4)), scale=1.0, detail=2.0).outputs['Fac'])
    drip = None
    for dz, k in ((0.05, 1.0), (0.12, 0.7)):
        sd, _, _ = splat_at(dz)
        v = nb.mul(sd, k)
        drip = v if drip is None else nb.mx(drip, v)
    drip = nb.mul(nb.mul(drip, dn), o['Drips'])
    m0 = nb.mx(nb.mx(mud, splat), drip)
    wet_cake = nb.maprange(nb.sub(line, zm), 0.0, 0.3, 1.0, 0.25, 'SMOOTHSTEP')
    # (above the line that map clamps to 1, which made every splash fresh and black: only the caked mud uses it)
    wet = nb.lerp(wet_cake, nb.mul(wet_cake, mud), shape_k)
    # most splashes have dried (pale, matt); a few are fresh and dark
    sw = nb.lerp(1.0, nb.add(0.12, nb.mul(nb.smooth(0.45, 0.75, nb.noise(wv, scale=nb.mul(o['Scale'], 1.3), detail=2.0).outputs['Fac']), 0.6)),
                 shape_k)
    wet = nb.mx(wet, nb.mx(nb.mul(splat, sw), drip))
    # drying crust: mud well below the line, late in the move, goes pale and cracks
    dry = nb.mul(nb.mul(nb.smooth(0.12, 0.45, nb.sub(line, zm)), nb.smooth(0.45, 1.0, prog)), o['Dry Crust'])
    crack_d = nb.voronoi(wv, scale=nb.mul(o['Scale'], 5.0), feature='DISTANCE_TO_EDGE').outputs['Distance']
    crack = nb.mul(nb.maprange(crack_d, 0.0, 0.035, 1.0, 0.0, 'SMOOTHSTEP'), dry)
    # Crack Detail: warped flakes at two sizes, cracks of uneven width, cracking only in patches, curled lips along
    # the cracks, a few flakes fallen off (paint shows) and every flake its own shade
    cd_k = o['Crack Detail']
    shp = o['Crack Sharpness']
    inv_s = nb.div(1.0, nb.mx(o['Scale'], 0.01))
    # the broad warp bends the cracks into curves: Crack Sharpness takes it out (voronoi edges are straight) and adds a
    # fine jag instead, so the cracks run straight and break up only in the detail
    cwarp = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.noise(wv, scale=nb.mul(o['Scale'], 1.5), detail=2.0).outputs['Color'],
                                       (0.5, 0.5, 0.5)), scale=nb.mul(nb.mul(inv_s, 0.6), nb.sub(1.0, nb.mul(shp, 0.92))))
    jag = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.noise(wv, scale=nb.mul(o['Scale'], 40.0), detail=3.0, rough=0.7).outputs['Color'],
                                     (0.5, 0.5, 0.5)), scale=nb.mul(nb.mul(inv_s, 0.035), shp))
    cwv = nb.vmath('ADD', nb.vmath('ADD', wv, cwarp), jag)
    c1 = nb.voronoi(cwv, scale=nb.mul(o['Scale'], 4.0), feature='DISTANCE_TO_EDGE').outputs['Distance']
    c2 = nb.voronoi(nb.vmath('ADD', cwv, (3.7, 1.3, 5.1)), scale=nb.mul(o['Scale'], 11.0), feature='DISTANCE_TO_EDGE').outputs['Distance']
    flake = nb.voronoi(cwv, scale=nb.mul(o['Scale'], 4.0), feature='F1')
    fr, fg, _ = nb.sep(flake.outputs['Color'])
    cwid = nb.add(0.012, nb.mul(nb.noise(wv, scale=nb.mul(o['Scale'], 3.0), detail=2.0).outputs['Fac'], 0.045))
    cwid = nb.mul(cwid, nb.sub(1.0, nb.mul(shp, 0.35)))
    k1s = nb.maprange(c1, 0.0, cwid, 1.0, 0.0, 'SMOOTHSTEP')
    k2s = nb.mul(nb.maprange(c2, 0.0, nb.mul(cwid, 0.6), 1.0, 0.0, 'SMOOTHSTEP'), 0.7)
    # sharp: a hard step at the crack edge instead of a smooth ramp
    k1h = nb.maprange(c1, nb.mul(cwid, 0.8), cwid, 1.0, 0.0)
    k2h = nb.mul(nb.maprange(c2, nb.mul(cwid, 0.45), nb.mul(cwid, 0.55), 1.0, 0.0), 0.8)
    k1 = nb.lerp(k1s, k1h, shp)
    k2 = nb.lerp(k2s, k2h, shp)
    # round 6: cracks only where the surface is flat - away from edges, bends and curved panels (the Bevel normal
    # over Crack Edge metres against the shading normal) - and fewer of them (Crack Amount raises the patch threshold)
    bev = nb.node('ShaderNodeBevel')
    bev.samples = 8
    nb.links.new(o['Crack Edge'], bev.inputs['Radius'])
    edot = nb.vmath('DOT_PRODUCT', bev.outputs['Normal'], nb.geometry().outputs['Normal'])
    flat = nb.lerp(1.0, nb.maprange(edot, 0.9992, 0.996, 1.0, 0.0, 'SMOOTHSTEP'), o['Crack Flat'])
    plo = nb.add(0.42, nb.mul(nb.sub(1.0, o['Crack Amount']), 0.22))
    patch0 = nb.maprange(nb.noise(wv, scale=nb.mul(o['Scale'], 0.8), detail=3.0).outputs['Fac'], plo, nb.add(plo, 0.16),
                         0.0, 1.0, 'SMOOTHSTEP')
    patch = nb.mul(patch0, flat)
    # the plain cracks (Crack Detail below 1) thin out with Crack Amount too, in the same patches
    crack = nb.mul(nb.mul(crack, flat), nb.lerp(1.0, patch0, nb.sub(1.0, o['Crack Amount'])))
    crack2 = nb.mul(nb.mul(nb.mx(k1, k2), patch), dry)
    crack = nb.lerp(crack, crack2, cd_k)
    lips = nb.mul(nb.mul(nb.mul(nb.maprange(c1, cwid, nb.mul(cwid, nb.sub(3.0, nb.mul(shp, 1.7))), 1.0, 0.0), patch), dry), cd_k)
    lost = nb.mul(nb.mul(nb.mul(nb.math('GREATER_THAN', fr, 0.88), patch), dry), cd_k)
    grit_v = nb.voronoi(wv, scale=nb.mul(o['Scale'], 28.0), feature='F1')
    grit = nb.mul(nb.maprange(grit_v.outputs['Distance'], 0.05, 0.22, 1.0, 0.0, 'SMOOTHSTEP'), nb.math('GREATER_THAN', nb.sep(grit_v.outputs['Color'])[0], 0.6))
    grit = nb.mul(grit, o['Grit'])
    m = nb.mul(m0, nb.one_minus(lost))
    col = nb.mixc(o['Mud Dry'], o['Mud Wet'], nb.mul(wet, nb.one_minus(dry)))
    col = nb.mixc(col, nb.mixc(o['Mud Dry'], (0.55, 0.5, 0.42), 0.35), nb.mul(dry, 0.55))
    # dried splashes keep a darker rim where the grit settled as they dried (the coffee-ring look)
    rim = nb.mul(lrim, nb.mul(nb.one_minus(mud), shape_k))
    col = nb.mixc(col, nb.mixc(o['Mud Wet'], o['Mud Dry'], 0.35), nb.mul(rim, 0.65))
    shade = nb.add(0.82, nb.mul(fg, 0.36))
    col = nb.mixc(col, nb.mixc(col, (0.0, 0.0, 0.0), nb.one_minus(shade), blend='MIX'), nb.mul(nb.mul(dry, cd_k), patch))
    col = nb.mixc(col, nb.mixc(col, (1.0, 1.0, 1.0), nb.mul(nb.sub(shade, 1.0), 0.5)),
                  nb.mul(nb.mul(dry, cd_k), nb.lerp(1.0, patch, nb.mx(o['Crack Flat'], nb.sub(1.0, o['Crack Amount'])))))
    col = nb.mixc(col, (0.012, 0.008, 0.005), nb.mul(crack, 0.9))
    col = nb.mixc(col, nb.mixc(o['Mud Dry'], (0.3, 0.28, 0.26), 0.5), nb.mul(grit, 0.6))
    rough = nb.lerp(0.95, nb.lerp(0.95, 0.22, o['Gloss']), nb.mul(nb.mx(wet, nb.mul(splat, 0.7)), nb.one_minus(dry)))
    height = nb.add(nb.add(nb.mul(nb.add(n, nb.mul(dots, 0.5)), m), nb.mul(grit, 0.6)), nb.mul(crack, -0.8))
    height = nb.add(nb.add(height, nb.mul(lips, 0.35)), nb.mul(rim, 0.3))
    # sharp cracks: each flake a flat plate at its own height, so the crack edges are crisp steps
    height = nb.add(height, nb.mul(nb.mul(nb.mul(nb.sub(fg, 0.5), 0.5), nb.mul(dry, patch)), nb.mul(shp, cd_k)))
    height = nb.add(height, nb.mul(nb.mul(crack, -0.4), shp))
    bmp = nb.bump(height, strength=o['Bump'], distance=0.012)
    mudsh = nb.principled(base=col, rough=rough, normal=bmp, spec=0.4,
                          coat=nb.mul(nb.mul(nb.mul(wet, o['Gloss']), nb.one_minus(dry)), 0.6), coat_rough=0.08)
    _out(nb, gout, nb.mixs(sh, mudsh, m))
    return g


# ---------------------------------------------------------------------------- wet
def build_wet_down(name='KFX_WetDown'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (0.0, 0.0, -1.0), None, None, '-Z = the wet front runs down from the top'),
        ('Darken', 'float', 0.45, 0.0, 1.0), ('Gloss', 'float', 0.04, 0.0, 1.0),
        ('Streaks', 'float', 0.6, 0.0, 2.0), ('Drip Speed', 'float', 0.5, -10.0, 10.0),
        ('Sheen', 'float', 0.6, 0.0, 2.0, 'Wet reflections laid over the surface'),
        ('Drops', 'float', 0.0, 0.0, 1.0, 'Beading droplets that build up with Progress'),
        ('Drop Size', 'float', 0.012, 0.001, 1.0, 'Droplet spacing in metres'),
        ('Rivulets', 'float', 0.0, 0.0, 2.0, 'Thin streams of water running down the sides'),
        ('Front', 'float', 1.0, 0.0, 1.0, '1 = the wet front sweeps over; 0 = everything gets wet at once (drizzle)'),
        ('Clear Water', 'float', 0.0, 0.0, 1.0, '1 = drips, drops and rivulets read as clear water (sharp highlights over '
                                                'the surface) instead of dark wet patches')],
        desc='Spin-off of Rainy Window / Rain Shader / Neoprene (Wet): the machine gets soaked, with sheen, running '
             'drips, droplets and rivulets.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    wv = _world(nb, vec, size)
    x, y, z = nb.sep(wv)
    streak_v = nb.comb(nb.mul(x, 18.0), nb.mul(y, 18.0), nb.mul(z, 1.2))
    st = nb.noise(streak_v, scale=1.0, detail=3.0).outputs['Fac']
    s = _sweep(nb, vec, o['Direction'])
    s2 = nb.add(s, nb.mul(nb.sub(st, 0.5), nb.mul(o['Streaks'], 0.35)))
    f = _front(nb, prog, 0.05, nb.mul(o['Streaks'], 0.18))
    swept = _behind(nb, s2, f, 0.05)
    wet = nb.mixf(prog, swept, o['Front'])
    drip_v = nb.comb(nb.mul(x, 40.0), nb.mul(y, 40.0), nb.add(nb.mul(z, 3.0), nb.mul(t, nb.mul(o['Drip Speed'], 3.0))))
    drip = nb.mul(nb.smooth(0.6, 0.7, nb.noise(drip_v, scale=1.0, detail=1.0).outputs['Fac']), wet)
    darker = nb.mixs(sh, nb.diffuse((0.0, 0.0, 0.0)), nb.mul(wet, nb.mul(o['Darken'], 0.6)))
    # the water film: a glossy layer ADDED over the soaked surface (like a clear coat) - some reflection face-on,
    # a lot at grazing angles - so wet reads as shine rather than just darker paint
    fres = nb.node('ShaderNodeFresnel')
    nb.inp(fres, 'IOR', 1.5)
    gloss = nb.node('ShaderNodeBsdfGlossy')
    nb.inp(gloss, 'Roughness', nb.add(o['Gloss'], 0.03))
    film_k = nb.clamp01(nb.mul(nb.mul(nb.add(fres.outputs[0], 0.06), wet), o['Sheen']))
    sheen = nb.adds(darker, nb.mixs(nb.emission((0.0, 0.0, 0.0), 0.0), gloss.outputs[0], film_k))
    film = nb.principled(base=(0.01, 0.01, 0.01), rough=o['Gloss'], coat=1.0, coat_rough=0.02, spec=0.6)
    clear = o['Clear Water']
    dark_k = nb.one_minus(clear)
    base = nb.mixs(sheen, film, nb.clamp01(nb.mul(nb.mul(drip, 0.35), dark_k)))

    def water_glint(mask, normal=None, k=1.0):
        # clear water over the surface: a sharp reflection added where the water is (strong at grazing angles)
        gl = nb.node('ShaderNodeBsdfGlossy')
        nb.inp(gl, 'Roughness', 0.015)
        fr = nb.node('ShaderNodeFresnel')
        nb.inp(fr, 'IOR', 1.33)
        if normal is not None:
            nb.inp(gl, 'Normal', normal)
            nb.inp(fr, 'Normal', normal)
        f = nb.clamp01(nb.mul(nb.mul(nb.mul(nb.add(fr.outputs[0], 0.12), mask), clear), k))
        return nb.mixs(nb.emission((0.0, 0.0, 0.0), 0.0), gl.outputs[0], f)

    base = nb.adds(base, water_glint(drip, k=1.2))
    # droplets: random cells, each with its own size, appear as Progress rises; domed normals catch the light
    dv = nb.voronoi(nb.vmath('SCALE', wv, scale=nb.div(1.0, o['Drop Size'])), scale=1.0, feature='F1')
    rr, rg, _ = nb.sep(dv.outputs['Color'])
    rad = nb.add(0.12, nb.mul(rr, 0.26))
    dd = nb.div(dv.outputs['Distance'], rad)
    inside = nb.maprange(dd, 0.85, 1.0, 1.0, 0.0, 'SMOOTHSTEP')
    present = nb.math('LESS_THAN', rg, nb.mul(wet, o['Drops']))
    drop = nb.mul(inside, present)
    dome = nb.mul(nb.one_minus(nb.mul(dd, dd)), drop)
    dn = nb.bump(dome, strength=0.8, distance=nb.mul(o['Drop Size'], 0.3))
    drop_sh = nb.principled(base=(0.02, 0.02, 0.022), rough=0.03, spec=0.8, normal=dn, coat=1.0, coat_rough=0.01)
    base = nb.mixs(base, drop_sh, nb.mul(nb.mul(drop, 0.85), dark_k))
    base = nb.adds(base, water_glint(drop, normal=dn, k=1.6))
    # rivulets on steep faces
    _, _, nz = nb.sep(nb.geometry().outputs['Normal'])
    steep = nb.maprange(nb.absf(nz), 0.3, 0.6, 1.0, 0.0, 'SMOOTHSTEP')
    rv = nb.noise(nb.comb(nb.mul(x, 55.0), nb.mul(y, 55.0), nb.add(nb.mul(z, 2.2), nb.mul(t, 2.5))), scale=1.0, detail=1.5).outputs['Fac']
    riv = nb.mul(nb.mul(nb.mul(nb.smooth(0.63, 0.69, rv), steep), wet), o['Rivulets'])
    riv_sh = nb.principled(base=(0.01, 0.01, 0.012), rough=0.02, spec=0.8, coat=1.0, coat_rough=0.01)
    base = nb.mixs(base, riv_sh, nb.clamp01(nb.mul(nb.mul(riv, 0.8), dark_k)))
    _out(nb, gout, nb.adds(base, water_glint(riv, k=1.4)))
    return g


# ---------------------------------------------------------------------------- heat
def build_heat_up(name='KFX_HeatUp'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Direction', 'vector', (0.0, 0.0, 1.0)), ('Max Temperature', 'float', 1250.0, 500.0, 12000.0),
        ('Glow Strength', 'float', 1.2, 0.0, 1000.0), ('Crack Scale', 'float', 3.5, 0.0, 1000.0),
        ('Body Glow', 'float', 0.015, 0.0, 10.0, 'Glow between the cracks (0 = cracks only)'),
        ('Oxide Color', 'color', (0.045, 0.03, 0.026)),
        ('Detail', 'float', 0.0, 0.0, 1.0, 'A second, finer crack network'),
        ('Burn Through', 'float', 0.0, 0.0, 1.0, 'The hottest metal burns away into holes with white-hot rims'),
        ('Embers', 'float', 0.0, 0.0, 1.0, 'Sparks drifting up off the hot metal'),
        ('Char', 'float', 0.0, 0.0, 1.0, 'Keeps the metal charred after it cools (key it up while it heats)')],
        desc='Spin-off of Lava (Lava level): the metal chars dark and glows through a crack network, hottest in the '
             'cracks; it can burn through and throw embers.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    t = time_value(nb)
    wv = _world(nb, vec, size)
    s = _sweep(nb, vec, o['Direction'])
    n = nb.noise(wv, scale=o['Crack Scale'], detail=5.0, rough=0.6).outputs['Fac']
    warp = nb.vmath('SCALE', nb.noise(wv, scale=2.0).outputs['Color'], scale=0.2)
    vd = nb.voronoi(nb.vmath('ADD', wv, warp), scale=nb.mul(o['Crack Scale'], 1.4), feature='DISTANCE_TO_EDGE').outputs['Distance']
    crack1 = nb.maprange(vd, 0.0, 0.025, 1.0, 0.0, 'SMOOTHSTEP')
    vd2 = nb.voronoi(nb.vmath('ADD', wv, nb.vmath('SCALE', warp, scale=0.5)), scale=nb.mul(o['Crack Scale'], 4.2), feature='DISTANCE_TO_EDGE').outputs['Distance']
    crack2 = nb.mul(nb.maprange(vd2, 0.0, 0.03, 1.0, 0.0, 'SMOOTHSTEP'), o['Detail'])
    crack = nb.mx(crack1, nb.mul(crack2, 0.8))
    hraw = nb.add(nb.sub(nb.mul(prog, 1.45), nb.mul(s, 0.9)), nb.add(nb.mul(nb.sub(n, 0.5), 0.45), nb.mul(crack, nb.mul(prog, 0.25))))
    h = nb.clamp01(hraw)
    ox = nb.principled(base=o['Oxide Color'], rough=0.5, metal=0.55)
    base = nb.mixs(sh, ox, nb.mx(nb.smooth(0.05, 0.45, h), nb.mul(o['Char'], 0.92)))
    hot = nb.smooth(0.5, 1.0, h)
    hc = nb.mul(hot, crack)
    # Blackbody colours are normalised to luminance 1, so a deep red is very bright per unit strength: the body
    # between the cracks gets a dull ~950 K glow at a tiny strength, the cracks run up to Max Temperature
    temp = nb.add(650.0, nb.mul(nb.sub(o['Max Temperature'], 650.0), nb.add(nb.mul(hot, 0.45), nb.mul(hc, 0.55))))
    strength = nb.mul(o['Glow Strength'], nb.add(nb.mul(nb.pw(hc, 2.0), 0.6), nb.mul(nb.pw(hot, 2.0), o['Body Glow'])))
    glow = nb.adds(base, nb.emission(nb.blackbody(temp), strength))
    # burn-through: holes where the heat runs highest, ringed white-hot
    start = nb.add(1.05, nb.mul(nb.one_minus(o['Burn Through']), 2.0))
    hb = nb.add(hraw, nb.mul(nb.sub(n, 0.5), 0.3))
    hole = nb.smooth(start, nb.add(start, 0.04), hb)
    rim = nb.mul(nb.maprange(nb.absf(nb.sub(hb, nb.add(start, 0.02))), 0.0, 0.07, 1.0, 0.0, 'SMOOTHSTEP'), nb.math('GREATER_THAN', o['Burn Through'], 0.001))
    rim_e = nb.emission(nb.blackbody(nb.add(1800.0, nb.mul(o['Max Temperature'], 0.6))), nb.mul(nb.mul(rim, o['Glow Strength']), 6.0))
    out = nb.adds(nb.mixs(glow, nb.transparent(), hole), rim_e)
    # embers lifting off the hottest metal
    ev = nb.vmath('ADD', wv, nb.comb(0.0, 0.0, nb.mul(t, -0.3)))
    vo = nb.voronoi(ev, scale=22.0, feature='F1')
    r, _, _ = nb.sep(vo.outputs['Color'])
    speck = nb.mul(nb.maprange(vo.outputs['Distance'], 0.0, 0.06, 1.0, 0.0, 'SMOOTHSTEP'), nb.math('GREATER_THAN', r, 0.6))
    tw = nb.add(0.5, nb.mul(0.5, nb.sin(nb.add(nb.mul(t, 11.0), nb.mul(r, 50.0)))))
    emb = nb.mul(nb.mul(nb.mul(speck, hot), tw), nb.mul(o['Embers'], nb.mul(o['Glow Strength'], 4.0)))
    out = nb.adds(out, nb.emission(nb.blackbody(1500.0), emb))
    _out(nb, gout, out)
    return g


# ---------------------------------------------------------------------------- overgrowth
def build_overgrowth(name='KFX_Overgrowth'):
    g, nb, gin, gout = new_group(name, BASE_IN + [
        ('Moss Color', 'color', (0.07, 0.15, 0.02)), ('Lichen Color', 'color', (0.42, 0.45, 0.16)),
        ('Scale', 'float', 4.0, 0.0, 1000.0), ('Up Bias', 'float', 0.6, 0.0, 5.0),
        ('Ground Bias', 'float', 0.45, 0.0, 5.0), ('Crevice Bias', 'float', 0.3, 0.0, 5.0),
        ('Bump', 'float', 0.6, 0.0, 10.0),
        ('Detail', 'float', 0.0, 0.0, 1.0, 'Extra layers: dark and bright moss, crusty lichen rings, soil, tiny leaves'),
        ('Soil Color', 'color', (0.06, 0.04, 0.025), None, None, 'Damp soil the moss grows out of, low down'),
        ('Leaf Color', 'color', (0.12, 0.28, 0.04), None, None, 'Tiny leaves sprouting in the thickest moss'),
        ('Lichen Color 2', 'color', (0.55, 0.36, 0.08), None, None, 'Second lichen (orange-yellow crusts)')],
        desc='Spin-off of the Lichen / Moss smart modules (Lichen Spread): moss and lichen take over an abandoned machine.')
    sh, vec, size, prog = _io(gin)
    o = gin.outputs
    wv = _world(nb, vec, size)
    _, _, zn = nb.sep(vec)
    _, _, nz = nb.sep(nb.geometry().outputs['Normal'])
    up = nb.mx(nz, 0.0)
    n1 = nb.noise(wv, scale=o['Scale'], detail=6.0, rough=0.62).outputs['Fac']
    n3 = nb.noise(wv, scale=nb.mul(o['Scale'], 9.0), detail=5.0, rough=0.7).outputs['Fac']
    field = nb.add(nb.add(nb.mul(n1, 0.6), nb.mul(up, o['Up Bias'])),
                   nb.add(nb.mul(nb.one_minus(zn), o['Ground Bias']), nb.mul(_crevice(nb, 0.2), o['Crevice Bias'])))
    t = nb.lerp(1.55, 0.45, prog)
    moss = nb.smooth(t, nb.add(t, 0.07), field)
    thick = nb.smooth(nb.add(t, 0.12), nb.add(t, 0.3), field)
    vdn = nb.voronoi(wv, scale=nb.mul(o['Scale'], 5.0), feature='F1')
    vd = vdn.outputs['Distance']
    lich = nb.mul(nb.maprange(vd, 0.05, 0.2, 1.0, 0.0, 'SMOOTHSTEP'), nb.smooth(nb.add(t, 0.12), nb.add(t, 0.25), nb.mul(field, 1.12)))
    # crusty lichen rings (detail): a pale rim round each lichen rosette, some of them orange
    ring = nb.mul(nb.maprange(nb.absf(nb.sub(vd, 0.17)), 0.0, 0.03, 1.0, 0.0, 'SMOOTHSTEP'), nb.mul(lich, o['Detail']))
    lr, _, _ = nb.sep(vdn.outputs['Color'])
    orange = nb.math('GREATER_THAN', lr, 0.62)
    cov = nb.mx(moss, nb.mul(lich, 0.85))
    # soil creeping out from under the moss near the ground
    soil = nb.mul(nb.mul(nb.smooth(nb.sub(t, 0.05), nb.add(t, 0.05), nb.add(field, 0.08)), nb.smooth(0.35, 0.0, zn)), nb.mul(o['Detail'], 0.8))
    # tiny leaves in the thickest moss
    lv = nb.voronoi(wv, scale=nb.mul(o['Scale'], 40.0), feature='F1')
    leaf = nb.mul(nb.mul(nb.maprange(lv.outputs['Distance'], 0.08, 0.3, 1.0, 0.0, 'SMOOTHSTEP'),
                         nb.math('GREATER_THAN', nb.sep(lv.outputs['Color'])[0], 0.55)), nb.mul(thick, o['Detail']))
    mossc = nb.mixc(o['Moss Color'], nb.mixc(o['Moss Color'], (0.02, 0.05, 0.01), 0.6), nb.mul(nb.smooth(0.4, 0.7, n1), o['Detail']))
    col = nb.mixc(mossc, o['Lichen Color'], nb.mx(nb.smooth(0.55, 0.8, n3), lich))
    col = nb.mixc(col, o['Lichen Color 2'], nb.mul(nb.mul(lich, orange), o['Detail']))
    col = nb.mixc(col, (0.62, 0.62, 0.5), nb.mul(ring, 0.7))
    col = nb.mixc(col, o['Leaf Color'], leaf)
    col = nb.mixc(col, o['Soil Color'], nb.mul(soil, nb.one_minus(thick)))
    height = nb.add(nb.add(nb.mul(n3, cov), nb.mul(leaf, 0.8)), nb.mul(thick, nb.mul(o['Detail'], 0.4)))
    bmp = nb.bump(height, strength=o['Bump'], distance=0.01)
    m = nb.principled(base=col, rough=0.95, sheen=nb.add(0.5, nb.mul(leaf, 0.3)), normal=bmp, spec=0.3)
    _out(nb, gout, nb.mixs(sh, m, nb.mx(cov, soil)))
    return g
