"""v49 Surfaces: for the round-21 Song Machines, written with surfaces_v43's shader math (S / X). Each reads the
attributes its visualizer stores.

  CLOCKWORK   Clockwork: brass wheels ('MX Brass'), polished steel pinions, arbors, lever and hands ('MX Steel'), a
              dark plate with Geneva stripes ('MX Plate'), ruby jewels ('MX Jewel') glowing on the kick, blued screws
              and hairspring ('MX Blued'), lume ('MX Lume') on the hands, the marks and each wheel's ring (its band)
  PRESSLINE   Press Line: dark steel presses ('MX Frame') with hazard stripes ('MX Hazard') on their crowns, steel rams
              and dies ('MX Steel') glowing 'MX Heat' from a strike, a dark belt ('MX Belt') with stripes moving with
              it, bright steel blanks ('MX Blank'), sparks ('MX Spark'), beacons ('MX Beacon')
  STRANDBEEST Strandbeest: pale tubes ('MX Tube') like the beach animals' electrical conduit, the joints glowing with
              their bands ('MX Joint'), the feet flashing 'MX Foot' as they land, dark rippled sand ('MX Sand'), the
              sprays and rings ('MX Spray') and prints ('MX Print') in light
  MUSICBOX    Music Box: a brass drum ('MX Brass'), a steel comb ('MX Comb') glowing 'MX Note' as each tooth rings, a
              dark box ('MX Box Wood'), the pins ('MX Pin') lit as they play, the rings of light from the tips, the
              lanes round the drum ('MX Marks')
  WAVEMACHINE Wave Machine: dark rods ('MX Rod') with their tips glowing by how far they are thrown, from 'MX Tip A'
              at the left to 'MX Tip B' at the right, a bright wire ('MX Wire'), the drivers flashing in their drum's
              colour ('MX Kick', 'MX Snare'), a dark frame ('MX Frame')
"""
import bpy

from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only, _lit  # noqa: F401


def _parts(s):
    part = s.attr('mx_part')
    return [s.eq(part, float(i)) for i in range(6)]


# ------------------------------------------------------------------------------------ CLOCKWORK
def clockwork(name, palette='STEEL', glow=1.0):
    """mx_part 0, the wheels: 'MX Brass', flashing 'MX Hot' x mx_hit (the escape wheel on its tick); 1, steel: 'MX
    Steel' polished (the lever flashing too); 2, the plate and bridges: 'MX Plate' with Geneva stripes across mx_age
    (x 'MX Stripes', 1); 3, the jewels: 'MX Jewel' glowing x mx_lvl; 4, blued steel: 'MX Blued'; 5, lume: 'MX Lume'
    glowing x mx_lvl - the rings in their band's light toward 'MX Hot'."""
    m = _new(name, 'CLOCKWORK')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.22)
    k = c['knobs']
    s = S(t)
    stripes = s.val('MX Stripes', 1.0)
    p0, p1, p2, p3, p4, p5 = _parts(s)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    age = s.attr('mx_age')
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    brass = s.rgb('MX Brass', '#d8ae5a')
    steel = s.rgb('MX Steel', '#b9bec8')
    plate = s.rgb('MX Plate', '#22242a')
    jewel = s.rgb('MX Jewel', '#ff2d55')
    blued = s.rgb('MX Blued', '#1f3fae')
    lume = s.rgb('MX Lume', '#8dffcf')
    # (Geneva stripes: soft bands across the plate, a little lighter on their crests)
    band = s.smooth(0.25, 0.5, s.abs(s.fract(age * 6.0) - 0.5) * 2.0) * stripes
    base = s.cmix(p1, brass, steel)
    base = s.cmix(p2, base, s.cscale(plate, 1.0 + band * 0.6))
    base = s.cmix(p3, base, jewel)
    base = s.cmix(p4, base, blued)
    base = s.cmix(p5, base, lume)
    rough = s.mix(p1, 0.3, 0.2)
    rough = s.mix(p2, rough, s.mix(band, 0.45, 0.32))
    rough = s.mix(p3, rough, 0.04)
    rough = s.mix(p4, rough, 0.15)
    rough = s.mix(p5, rough, 0.5)
    metal = 1.0 - p3 - p5
    em = s.cmix(s.smooth(0.8, 2.5, hit), brass, hot)
    em = s.cmix(p1, em, s.cmix(s.smooth(0.8, 2.5, hit), steel, hot))
    em = s.cmix(p3, em, s.cmix(s.smooth(1.5, 4.0, lv), jewel, hot))
    em = s.cmix(p5, em, s.cmix(s.smooth(2.0, 5.0, lv), lume, hot))
    strength = g0 * ((p0 + p1) * (hit * 0.25 + 0.04) + p3 * lv + p5 * lv)
    return _lit(t, m, base, rough, s.mix(p2, 0.6, 0.2), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ PRESSLINE
def pressline(name, palette='STEEL', glow=1.0):
    """mx_part 0, the presses' frames: 'MX Frame' dark steel, their crowns banded with 'MX Hazard' stripes up high; 1,
    the rams and dies: 'MX Steel', glowing 'MX Heat' toward 'MX Hot' x mx_hit (a strike); 2, the belt: 'MX Belt' with
    lighter stripes moving with it (mx_age, x 'MX Belt Stripes'); 3, the blanks: 'MX Blank' bright steel, the hats'
    holes dark (mx_val), glowing 'MX Heat' as they're struck; 4, the sparks: 'MX Spark' to 'MX Hot' x mx_lvl; 5, the
    beacons: 'MX Beacon' x mx_lvl. v50, the Industrial Detail's pieces by mx_ind: 1 'MX Paint' worn and grimy (darker
    low down and in streaks and blotches x 'MX Grime', rust coming through, the steel showing where it is worn; the
    bed's hazard stripes, mx_val 1), 2 'MX Chrome', 3 'MX Bare' steel touched with 'MX Rust', 4 'MX Rubber', 5 'MX
    Cabinet' (the gauge's face white, mx_val 1), 6 lamps - green, amber, red by mx_u - x mx_lvl x 'MX Lamp Light', 7
    'MX Tread' plate (raised diamonds, oil stains, fading to black away from the line); the industrial dies (part 1,
    mx_ind 3) glow from their strikes (x mx_hit x 0.35)."""
    m = _new(name, 'PRESSLINE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    bstr = s.val('MX Belt Stripes', 1.0)
    p0, p1, p2, p3, p4, p5 = _parts(s)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 100.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    age = s.attr('mx_age')
    val = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    frame = s.rgb('MX Frame', '#24272d')
    hazard = s.rgb('MX Hazard', '#f2b21b')
    steel = s.rgb('MX Steel', '#8d929b')
    heat = s.rgb('MX Heat', '#ff5a14')
    belt = s.rgb('MX Belt', '#0d0e10')
    blank = s.rgb('MX Blank', '#d3d7de')
    spark = s.rgb('MX Spark', '#ffb347')
    beacon = s.rgb('MX Beacon', '#ff3b2f')
    strip = s.smooth(0.45, 0.5, s.fract(age * 2.2)) * (1.0 - s.smooth(0.95, 1.0, s.fract(age * 2.2))) * bstr
    # (the crowns' hazard stripes: mx_val 1 there, diagonal bands across mx_age)
    haz = val * s.smooth(0.48, 0.52, s.fract(age * 3.0))
    base = s.cmix(p1, s.cmix(haz * p0, frame, hazard), steel)
    base = s.cmix(p2, base, s.cmix(strip * 0.6, belt, s.cscale(belt, 4.0)))
    base = s.cmix(p3, base, s.cmix(val, blank, belt))
    base = s.cmix(p4, base, spark)
    base = s.cmix(p5, base, beacon)
    rough = s.mix(p1, s.mix(haz, 0.45, 0.35), 0.25)
    rough = s.mix(p2, rough, 0.8)
    rough = s.mix(p3, rough, 0.18)
    metal = s.mix(p2, 0.9, 0.0) * (1.0 - p4 - p5)
    em = s.cmix(s.smooth(0.6, 2.0, hit), heat, hot)
    em = s.cmix(p4, em, s.cmix(s.smooth(0.3, 0.9, hit), spark, hot))
    em = s.cmix(p5, em, s.cmix(s.smooth(0.6, 1.0, hit), beacon, hot))
    # ---- v50, the Industrial Detail's materials (mx_ind)
    ind = s.attr('mx_ind')
    has = s.gt(ind, 0.5)
    i1, i2, i3, i4, i5, i6, i7 = (s.eq(ind, float(i)) for i in range(1, 8))
    grime_k = s.val('MX Grime', 1.0)
    lamp_k = s.val('MX Lamp Light', 1.5)
    P = t.node('ShaderNodeNewGeometry', s.loc()).outputs['Position']
    px, py, pz = s.sep(P)
    blotch = s.noise(P, scale=2.2, detail=4.0, rough=0.6)
    streak = s.noise(s.vec(px * 9.0, py * 9.0, pz * 0.6), scale=1.0, detail=3.0, rough=0.55)
    speck = s.noise(P, scale=11.0, detail=2.0, rough=0.5)
    low = 1.0 - s.smooth(0.0, 1.4, pz)
    grime = s.clamp((s.smooth(0.45, 0.75, blotch) * 0.45 + s.smooth(0.5, 0.8, streak) * 0.5 + low * 0.35) * grime_k)
    rust_m = s.smooth(0.6, 0.72, blotch * 0.6 + streak * 0.5) * grime_k
    worn = s.smooth(0.66, 0.74, speck) * (1.0 - val)
    paint = s.rgb('MX Paint', '#4f5f57')
    rust = s.rgb('MX Rust', '#5e3219')
    bare = s.rgb('MX Bare', '#3a3d42')
    c1 = s.cmix(haz, paint, s.cscale(hazard, 0.85))
    c1 = s.cmix(s.clamp(rust_m * 0.8), c1, rust)
    c1 = s.cmix(worn, c1, s.rgb('MX Chrome', '#cfd3d9'))
    c1 = s.cscale(c1, 1.0 - grime * 0.48)
    c3 = s.cscale(s.cmix(s.clamp(rust_m * 0.5), bare, rust), 1.0 - grime * 0.4)
    c5 = s.cmix(val, s.cscale(s.rgb('MX Cabinet', '#6e7378'), 1.0 - grime * 0.3), s.vec(0.82, 0.8, 0.74))
    lamp_c = s.cmix(s.smooth(0.5, 1.0, s.attr('mx_u')), s.cmix(s.smooth(0.0, 0.5, s.attr('mx_u')),
                                                               s.vec(0.12, 1.0, 0.22), s.vec(1.0, 0.55, 0.05)),
                    s.vec(1.0, 0.07, 0.03))
    # (tread plate: raised diamonds in rows, alternating, oil on it, fading out away from the line)
    tu, tv = px * 9.0, py * 9.0
    row = s.mod(s.floor(tv), 2.0)
    du = s.fract(tu + row * 0.5) - 0.5
    dv = s.fract(tv) - 0.5
    lozenge = s.lt(s.abs(du * (row * 2.0 - 1.0) + dv * 0.6) + s.abs(dv * 1.6 - du * 0.3), 0.22)
    oil = s.smooth(0.55, 0.7, s.noise(P, scale=0.9, detail=3.0, rough=0.6))
    fade = s.smooth(6.5, 3.5, s.abs(px)) * s.smooth(2.4, 1.3, s.abs(py))
    c7 = s.cscale(s.cmix(lozenge * 0.6, s.rgb('MX Tread', '#3f4247'), s.vec(0.42, 0.43, 0.45)),
                  fade * (1.0 - oil * 0.55))
    bi = s.cmix(i1, base, c1)
    bi = s.cmix(i2, bi, s.rgb('MX Chrome', '#cfd3d9'))
    bi = s.cmix(i3, bi, c3)
    bi = s.cmix(i4, bi, s.rgb('MX Rubber', '#0c0c0d'))
    bi = s.cmix(i5, bi, c5)
    bi = s.cmix(i6, bi, s.vec(0.04, 0.04, 0.04))
    bi = s.cmix(i7, bi, c7)
    base = s.cmix(has, base, bi)
    ri = s.mix(i1, rough, s.mix(worn, 0.55 + grime * 0.3, 0.25))
    ri = s.mix(i2, ri, 0.06)
    ri = s.mix(i3, ri, 0.36 + rust_m * 0.3)
    ri = s.mix(i4, ri, 0.6)
    ri = s.mix(i5, ri, 0.45)
    ri = s.mix(i6, ri, 0.3)
    ri = s.mix(i7, ri, s.mix(oil, s.mix(lozenge, 0.45, 0.3), 0.12))
    rough = s.mix(has, rough, ri)
    mi = s.mix(i1, metal, worn * 0.9)
    mi = s.mix(i2 + i3 + i7, mi, 1.0 - rust_m * 0.6)
    mi = s.mix(i4 + i5 + i6, mi, 0.0)
    metal = s.mix(has, metal, mi)
    em = s.cmix(i6, em, lamp_c)
    strength = g0 * (p1 * (lv + i3 * hit * 0.35) + p3 * lv + p4 * lv + p5 * lv * s.mix(i6, 1.0, lamp_k))
    return _lit(t, m, base, rough, s.mix(p0, 0.3, 0.5), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ STRANDBEEST
def strandbeest(name, palette='STEEL', glow=1.0):
    """mx_part 0, the frame: 'MX Tube' (the crankshaft glowing 'MX Hot' x mx_lvl on the kick); 1, the legs' bars: 'MX
    Tube'; 2, the joints: 'MX Joint' glowing x mx_lvl (their band); 3, the feet: 'MX Foot' flashing toward 'MX Hot' x
    mx_lvl; 4, the sand: 'MX Sand' with ripples across mx_age (x 'MX Ripples', 1); 5, the sprays and rings: 'MX Spray'
    x mx_lvl, the prints (mx_u 1) 'MX Print'."""
    m = _new(name, 'STRANDBEEST')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.4)
    k = c['knobs']
    s = S(t)
    rip = s.val('MX Ripples', 1.0)
    p0, p1, p2, p3, p4, p5 = _parts(s)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    age = s.attr('mx_age')
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    tube = s.rgb('MX Tube', '#e7dcbc')
    joint = s.rgb('MX Joint', '#ff8a3d')
    foot = s.rgb('MX Foot', '#ffd28a')
    sand = s.rgb('MX Sand', '#2b241c')
    spray = s.rgb('MX Spray', '#ffb36b')
    prt = s.rgb('MX Print', '#ff7a3a')
    ripple = s.smooth(0.3, 0.7, s.sin(age * 9.0) * 0.5 + 0.5) * rip
    base = s.cmix(p2, tube, s.cscale(joint, 0.6))
    base = s.cmix(p3, base, s.cscale(foot, 0.5))
    base = s.cmix(p4, base, s.cscale(sand, 0.8 + ripple * 0.5))
    base = s.cmix(p5, base, s.cmix(s.smooth(0.5, 1.0, u), spray, prt))
    rough = s.mix(p2, 0.38, 0.25)
    rough = s.mix(p4, rough, 0.95)
    metal = p2 * 0.6
    em = s.cmix(s.smooth(1.0, 4.0, lv), joint, hot)
    em = s.cmix(p0, em, hot)
    em = s.cmix(p3, em, s.cmix(s.smooth(1.0, 3.0, lv), foot, hot))
    em = s.cmix(p5, em, s.cmix(s.smooth(0.5, 1.0, u), s.cmix(s.smooth(0.6, 1.0, hit), spray, hot), prt))
    strength = g0 * (p0 * lv * 0.5 + p2 * lv + p3 * lv + p5 * lv)
    return _lit(t, m, base, rough, s.mix(p4, 0.35, 0.0), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ MUSICBOX
def musicbox(name, palette='STEEL', glow=1.0):
    """mx_part 0, brass: 'MX Brass' (the drum warming 'MX Hot' x mx_hit on the kick); 1, the comb: 'MX Comb' polished
    steel, a ringing tooth glowing 'MX Note' toward 'MX Hot' x mx_lvl; 2, the box: 'MX Box Wood' lacquered; 3, the
    pins: 'MX Pin' steel, lit 'MX Note' x mx_lvl after they play; 4, the rings: 'MX Note' x mx_lvl; 5, the lanes:
    'MX Marks' x mx_lvl."""
    m = _new(name, 'MUSICBOX')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.2)
    k = c['knobs']
    s = S(t)
    notek = s.val('MX Note Light', 1.0)
    p0, p1, p2, p3, p4, p5 = _parts(s)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    brass = s.rgb('MX Brass', '#c99a46')
    comb = s.rgb('MX Comb', '#c4c9d2')
    wood = s.rgb('MX Box Wood', '#1a0f0a')
    pin = s.rgb('MX Pin', '#d9dde4')
    note = s.rgb('MX Note', '#ffcf7a')
    marks = s.rgb('MX Marks', '#7a5a2a')
    base = s.cmix(p1, brass, comb)
    base = s.cmix(p2, base, wood)
    base = s.cmix(p3, base, pin)
    base = s.cmix(p4, base, note)
    base = s.cmix(p5, base, marks)
    rough = s.mix(p1, 0.34, 0.12)
    rough = s.mix(p2, rough, 0.3)
    rough = s.mix(p4, rough, 0.5)
    metal = 1.0 - p2 - p4
    em = s.cmix(s.smooth(1.5, 4.0, lv), note, hot)
    em = s.cmix(p0, em, hot)
    em = s.cmix(p5, em, marks)
    strength = g0 * (p0 * hit * 0.2 + (p1 + p3 + p4) * lv * notek + p5 * lv)
    return _lit(t, m, base, rough, s.mix(p2, 0.3, 0.9), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ WAVEMACHINE
def wavemachine(name, palette='STEEL', glow=1.0):
    """mx_part 0, the frame: 'MX Frame'; 1, the rods: 'MX Rod' dark satin metal; 2, the tips: from 'MX Tip A' at the
    left to 'MX Tip B' at the right (mx_u), glowing x mx_lvl toward 'MX Hot' as they're thrown (mx_val); 3, the wire:
    'MX Wire' glowing x mx_lvl; 4, the drivers: 'MX Kick' at the left and 'MX Snare' at the right (mx_u), flashing x
    mx_lvl."""
    m = _new(name, 'WAVEMACHINE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    tipk = s.val('MX Tip Glow', 1.0)
    p0, p1, p2, p3, p4, p5 = _parts(s)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    tip = s.cmix(u, s.rgb('MX Tip A', '#ff4f8b'), s.rgb('MX Tip B', '#36c9ff'))
    drv = s.cmix(s.smooth(0.4, 0.6, u), s.rgb('MX Kick', '#ff4f8b'), s.rgb('MX Snare', '#36c9ff'))
    wire = s.rgb('MX Wire', '#d8dde6')
    base = s.cmix(p1, s.rgb('MX Frame', '#1d1f24'), s.rgb('MX Rod', '#2a2d33'))
    base = s.cmix(p2, base, tip)
    base = s.cmix(p3, base, wire)
    base = s.cmix(p4, base, s.cscale(drv, 0.4))
    rough = s.mix(p1, 0.5, 0.3)
    rough = s.mix(p2, rough, 0.2)
    metal = (p0 + p1 + p3) * 0.85
    em = s.cmix(s.smooth(0.55, 1.0, val), tip, hot)
    em = s.cmix(p3, em, wire)
    em = s.cmix(p4, em, s.cmix(s.smooth(2.0, 5.0, lv), drv, hot))
    strength = g0 * (p2 * lv * tipk + p3 * lv + p4 * lv)
    del p5
    return _lit(t, m, base, rough, 0.3, metal, em, strength, palette)


_REG = (('CLOCKWORK', clockwork, 'Clockwork', 'Clockwork: brass wheels, polished steel, a striped plate, ruby jewels, '
                                               'blued screws, lume'),
        ('PRESSLINE', pressline, 'Press Line', 'Press Line: dark steel presses with hazard stripes, hot dies, a moving '
                                                'belt, bright blanks, sparks'),
        ('STRANDBEEST', strandbeest, 'Strandbeest', 'Strandbeest: pale tubes, glowing joints, hot feet, dark rippled '
                                                     'sand'),
        ('MUSICBOX', musicbox, 'Music Box', 'Music Box: a brass drum, a steel comb glowing as it rings, a dark box'),
        ('WAVEMACHINE', wavemachine, 'Wave Machine', 'Wave Machine: dark rods, their tips glowing as they\'re thrown, '
                                                     'a bright wire'),)
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'CLOCKWORK': (('MX Stripes', 'Geneva Stripes'),),
    'PRESSLINE': (('MX Belt Stripes', 'Belt Stripes'), ('MX Grime', 'Grime'), ('MX Lamp Light', 'Lamp Light')),
    'STRANDBEEST': (('MX Ripples', 'Sand Ripples'),),
    'MUSICBOX': (('MX Note Light', 'Note Light'),),
    'WAVEMACHINE': (('MX Tip Glow', 'Tip Light'),),
}
for _nm, _lab in (('MX Jewel', 'Jewels'), ('MX Blued', 'Blued Steel'), ('MX Lume', 'Lume'), ('MX Hazard', 'Hazard '
                  'Stripes'), ('MX Belt', 'Belt'), ('MX Blank', 'Blanks'), ('MX Beacon', 'Beacons'),
                  ('MX Tube', 'Tubes'), ('MX Joint', 'Joints'), ('MX Foot', 'Feet'), ('MX Spray', 'Sand Spray'),
                  ('MX Print', 'Prints'), ('MX Comb', 'Comb'), ('MX Box Wood', 'Box'), ('MX Pin', 'Pins'),
                  ('MX Note', 'Notes'), ('MX Rod', 'Rods'), ('MX Tip A', 'Tips (Left)'), ('MX Tip B', 'Tips (Right)'),
                  ('MX Paint', 'Paint'), ('MX Rust', 'Rust'), ('MX Bare', 'Bare Steel'), ('MX Rubber', 'Rubber'),
                  ('MX Cabinet', 'Cabinets'), ('MX Tread', 'Tread Plate'), ('MX Chrome', 'Chrome')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
