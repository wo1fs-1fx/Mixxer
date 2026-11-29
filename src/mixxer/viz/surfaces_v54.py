"""v54 Surfaces: Modular 5, round 26. The modules' surfaces and the Screen's new pictures and time slip.

  DUST         Points of light (MX Chaos): emission over a see-through surface, Blended, so where the points crowd
               they add up, like a fractal flame's histogram; each point in 'MX Dust A' to 'MX Dust B' by its colour
               (mx_u), toward 'MX Hot' as it flashes (mx_hit), as bright as its light (mx_lvl)
  CELLS        A cellular automaton's cells (MX Automaton) as rounded phosphor dots: live ones bright, the dying and
               the dead's afterglow in a second colour
  TRACESLIP,   Time slip (CGMatter's time displacement, on the Screen's v54 History By Radial and Blocks): Circuit
  HEXSLIP,     Traces, Hex HUD and Radar Sweep drawn exactly as v52 draws them, but every point reading the song at
  RADARSLIP    its own moment - the History's values in place of now's - so blocks of the board run a beat or two
               late, or rings of the screen each further back; the slipped parts tinted toward 'MX Slip' by 'MX Slip
               Tint', and the whole picture flashing with the kick now ('MX Slip Flash') so it still lands on the beat
  TWISTER      Twister: the demo scene's twisting bar - five square bars standing across the screen, each turning a
               quarter on every beat as a wave of twist climbs it (as big as the bass), only the faces toward you
               drawn, lit by how square they face you, their edges bright and rows of data scrolling up them as loud as
               each bar's band; the kick swells them and flashes the edges
  VECTORMON    Vector Monitor: a vector display's beam drawing a wireframe cube round a counter-turning octahedron,
               a quarter turn on every beat, the near edges brighter, the beam dwelling bright on the corners, over a
               perspective ground grid flowing toward you on the beat; the kick punches it out, the hats jitter the
               beam, the snare jumps the picture sideways
  ARROWS       Arrow Field: CGMatter's arrows aiming at wandering dots - a field of needles, one in each cell, each
               pointing where the drums pull it: four charges (the kick, the snare, the hats, the bass) wandering the
               screen, each pulling as hard as its drum; a needle longer and brighter the harder it is pulled, in the
               colour of the drum pulling hardest; every kick flashes the field
"""
import math

from . import surfaces, surfaces_v52
from .surfaces import _T, _core, _new, _out  # noqa: F401
from .surfaces_v43 import S, X, _emit_only  # noqa: F401
from .surfaces_v51 import _screen_surface
from .surfaces_v52 import _line, _xy

TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi


def _add_only(t, m, col, strength, palette):
    """Pure light added over what is behind it: emission + transparent, Blended (EEVEE draws points of a Blended
    material, not black ones)."""
    em = t.node('ShaderNodeEmission', (2600, 300))
    t.link(S.sock(col), em.inputs['Color'])
    t.link(S.sock(strength), em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (2600, 100))
    add = t.node('ShaderNodeAddShader', (2800, 200))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0], (3000, 200))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ DUST (MX Chaos)
def dust(name, palette='STEEL', glow=1.0):
    """Points of light: colour 'MX Dust A' -> 'MX Dust B' along mx_u (a chaos point's colour, the average of the
    maps it went through), pushed toward 'MX Hot' by mx_hit x 'MX Flash White'; strength 'MX Glow' x mx_glow x
    mx_lvl x 'MX Dust Gain'. Emission + transparent, Blended: crowded points add up."""
    m = _new(name, 'DUST')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    lvl = s.max(s.attr('mx_lvl'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    col = s.cmix(u, s.rgb('MX Dust A', '#ff8a1e'), s.rgb('MX Dust B', '#ff2a6a'))
    col = s.cmix(s.clamp(hit * s.val('MX Flash White', 0.2), 0.0, 1.0), col, X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0) * lvl * s.val('MX Dust Gain', 1.0)
    return _add_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ CELLS (MX Automaton)
def cells(name, palette='STEEL', glow=1.0):
    """A cellular automaton's cells as phosphor dots: in each square (mxa_q, -1 - 1 across it) a rounded square
    (|x|^4 + |y|^4 under 'MX Dot Round'^4, eased over its edge) with a hotter core; a live cell in 'MX Cell A' going
    toward 'MX Hot' as it flashes (mx_hit x 'MX Flash White'), a dying one and an afterglow in 'MX Cell B'; strength
    'MX Glow' x mx_glow x mx_lvl. Emission only."""
    m = _new(name, 'CELLS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    qx, qy, _qz = s.sep(s.vattr('mxa_q'))
    ax, ay = s.abs(qx), s.abs(qy)
    r4 = ax * ax * ax * ax + ay * ay * ay * ay
    rr = s.sqrt(s.sqrt(r4))
    rd = s.val('MX Dot Round', 0.86)
    mask = 1.0 - s.smooth(rd - 0.14, rd, rr)
    core = s.exp(rr * rr * -3.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    live = s.gt(val, 0.75)
    col = s.cmix(live, s.rgb('MX Cell B', '#1f7a4a'), s.rgb('MX Cell A', '#56ff9a'))
    col = s.cmix(s.clamp(hit * s.val('MX Flash White', 0.25) * live, 0.0, 1.0), col, X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0) * s.max(s.attr('mx_lvl'), 0.0) * mask * \
        (core * 0.7 + 0.6)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ time slip (MX Screen v54)
def _screen_slip(s):
    """The Screen's song values at each point's own moment (its share of History beats ago): the History's in place
    of now's, under the same names, so a picture drawn for now draws the slip."""
    x, y, _z = s.sep(s.vattr('mxs_xy'))
    return {'x': x, 'y': y, 'b': s.attr('mxs_bh'), 'tk': s.attr('mxs_tkh'), 'bar': s.attr('mxs_barh'),
            'k': s.clamp(s.attr('mxs_kh'), 0.0, 1.5), 'sn': s.clamp(s.attr('mxs_sh'), 0.0, 1.5),
            'h': s.clamp(s.attr('mxs_hh'), 0.0, 1.5), 'bass': s.clamp(s.attr('mxs_bah'), 0.0, 1.5),
            'e': s.clamp(s.attr('mxs_eh'), 0.0, 1.5), 'lv': s.clamp(s.attr('mxs_lh'), 0.0, 1.5),
            'gl': s.max(s.attr('mx_glow'), 0.0)}


def _slip_surface(kind, draw):
    def build(name, palette='STEEL', glow=1.0):
        m = _new(name, kind)
        t = _T(m)
        c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
        k = c['knobs']
        s = S(t)
        q = _screen_slip(s)
        col, strength = draw(s, q, X(s, k['MX Hot']), X(s, k['MX Glow']) * q['gl'])
        lag = s.clamp(s.attr('mxs_lag'), 0.0, 1.0)
        col = s.cmix(s.clamp(lag * s.val('MX Slip Tint', 0.3), 0.0, 1.0), col, s.rgb('MX Slip', '#ff3d8b'))
        strength = strength * (s.clamp(s.attr('mxs_k'), 0.0, 1.5) * s.val('MX Slip Flash', 0.5) + 1.0)
        return _emit_only(t, m, col, strength, palette)
    build.__name__ = kind.lower()
    build.__doc__ = draw.__doc__
    return build


traceslip = _slip_surface('TRACESLIP', surfaces_v52.DRAW['TRACES'])
hexslip = _slip_surface('HEXSLIP', surfaces_v52.DRAW['HEXHUD'])
radarslip = _slip_surface('RADARSLIP', surfaces_v52.DRAW['RADARSWEEP'])

# ------------------------------------------------------------------------------------ TWISTER
def _draw_twister(s, q, hot, g0):
    """x, y the screen in metres. Five bars 'MX Twist Spacing' apart across it (the lows' on the left), each a square
    bar of corner radius R = 'MX Twist Width' (x 1 + 0.28 the kick) turning about its upright axis: at height y by a =
    the beats stepped x a quarter turn + 'MX Twist' x (0.4 + 0.8 the bass) x sin(1.4 y - 1.6 beats + its column) +
    its column x 0.7. Its corners at x = R sin(a + k pi/2); face k (corner k to k + 1) is drawn where it faces you
    (x2 > x1), lit by (x2 - x1) / (R sqrt 2), its edges 'MX Line Width' lines; on each face rows of data 1/8 m apart
    scrolling up two rows a beat, a row lit as a bar of its own length where a hash is under the bar's band (mx_lvl
    at its middle) - flickering with the hats; faces in 'MX Twist A' and 'MX Twist B' by turns, lit rows toward
    'MX Hot'; the kick flashes the edges."""
    n = 5
    x, y = _xy(q)
    sp = s.val('MX Twist Spacing', 2.05)
    r0 = s.val('MX Twist Width', 0.48)
    tw = s.val('MX Twist', 1.3)
    ew = s.val('MX Line Width', 0.02)
    ci = s.clamp(s.floor(x / sp + n * 0.5), 0.0, n - 1.0)
    lx = x - (ci - (n - 1) * 0.5) * sp
    R = r0 * (q['k'] * 0.28 + 1.0)
    a = q['tk'] * HALF_PI + tw * (q['bass'] * 0.8 + 0.4) * s.sin(y * 1.4 - q['b'] * 1.6 + ci * 0.9) + ci * 0.7
    xs = [s.sin(a + k * HALF_PI) * R for k in range(4)]
    rr = y * 8.0 - q['b'] * 2.0
    row = s.floor(rr)
    rin = s.gt(s.fract(rr), 0.18) * s.lt(s.fract(rr), 0.82)
    lvl = q['lv']
    fill, edges, data, face_b = 0.0, 0.0, 0.0, 0.0
    for k in range(4):
        x1, x2 = xs[k], xs[(k + 1) % 4]
        w_ = x2 - x1
        vis = s.gt(w_, 0.0)
        inside = vis * s.gt(lx, x1) * s.lt(lx, x2)
        u = (lx - x1) / s.max(w_, 0.0001)
        shade = s.clamp(w_ / (R * 1.4142), 0.0, 1.0)
        near = s.min(s.abs(lx - x1), s.abs(lx - x2))
        edges = edges + _line(s, near, ew) * vis * s.gt(lx, x1 - ew * 3.0) * s.lt(lx, x2 + ew * 3.0) * \
            (shade * 0.6 + 0.4)
        hl = s.hash(row, ci * 4.0 + k, 3.0)
        on = s.lt(s.hash(row, ci * 4.0 + k, 7.0), lvl * 0.85 + 0.1 + q['h'] * 0.1)
        bar_ = s.gt(u, 0.1) * s.lt(u, 0.1 + 0.8 * (hl * 0.6 + 0.4)) * rin * on
        fill = fill + inside * shade
        data = data + inside * bar_ * (shade * 0.7 + 0.3)
        face_b = face_b + inside * float(k % 2)
    col = s.cmix(face_b, s.rgb('MX Twist A', '#2fe0ff'), s.rgb('MX Twist B', '#3a6bff'))
    col = s.cmix(s.clamp(data * 0.7 + edges * q['k'] * 0.5, 0.0, 1.0), col, hot)
    strength = g0 * (fill * 0.1 + data * (lvl * 0.5 + 0.6) + edges * (q['k'] * 0.9 + 0.75)) * (q['k'] * 0.25 + 0.9)
    return col, strength


# ------------------------------------------------------------------------------------ VECTORMON
CUBE = [(sx, sy, sz) for sx in (-1.0, 1.0) for sy in (-1.0, 1.0) for sz in (-1.0, 1.0)]
CUBE_E = [(i, j) for i in range(8) for j in range(i + 1, 8)
          if sum(abs(a - b) > 0.5 for a, b in zip(CUBE[i], CUBE[j])) == 1]
OCTA = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, -1.0)]
OCTA_E = [(i, j) for i in range(6) for j in range(i + 1, 6) if not (i // 2 == j // 2)]


def _vm(s, op, a, b=None, c=None, scale=None):
    """A Vector Math node (op on a, b, c: vectors, sockets or numbers; SCALE by scale); DOT_PRODUCT, LENGTH and
    DISTANCE give a number. The beam's geometry in vectors, so each edge is a handful of nodes."""
    n = s.t.node('ShaderNodeVectorMath', s.loc(), operation=op)
    for i, v in enumerate((a, b, c)):
        if v is not None:
            s._in(n.inputs[i], v)
    if scale is not None:
        s._in(n.inputs['Scale'], scale)
    return X(s, n.outputs['Value']) if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']


def _clamped(x_):
    """x_'s math node clamped to 0 - 1 (its own Clamp, no extra nodes)."""
    x_.s.node.use_clamp = True
    return x_


def _project(s, v, ay, ax, fk, cy):
    """A vertex v (a constant) turned by ay about the upright axis, then ax about the across one, seen in perspective
    (fk the size x the distance, VDIST its units away): (its place on the screen, a vector with z 0; its depth, -1
    near to 1 far)."""
    r = s.t.node('ShaderNodeVectorRotate', s.loc(), rotation_type='Y_AXIS')
    s._in(r.inputs['Vector'], v)
    s._in(r.inputs['Angle'], ay)
    r2 = s.t.node('ShaderNodeVectorRotate', s.loc(), rotation_type='X_AXIS')
    s.t.link(r.outputs['Vector'], r2.inputs['Vector'])
    s._in(r2.inputs['Angle'], ax)
    z = s.sep(r2.outputs['Vector'])[2]
    f = fk / (z + VDIST)
    return _vm(s, 'MULTIPLY_ADD', r2.outputs['Vector'], s.vec(f, f, 0.0), (0.0, cy, 0.0)), z


VDIST = 4.5


def _draw_vector(s, q, hot, g0):
    """x, y the screen in metres. A wireframe cube (corners +/-1) round an octahedron (+/-0.95 on the axes), 'MX
    Solid Size' (x 1 + 0.12 the kick) seen in perspective from 4.5 of its units: the cube turning a quarter on every
    beat about the upright (eased, the beats stepped) and rocking about the across axis with the bars; the
    octahedron the other way, half as fast. Each edge a beam line 'MX Beam Width' wide with a halo, its brightness
    by its depth (the near edges 1, the far 0.45); the corners where the beam dwells brighter. The hats jitter the
    beam (rows shifted by a hash x the hats), the snare jumps the picture sideways. Below, a ground grid in
    perspective flowing toward you a line every beat, as bright as the bass. 'MX Beam A' the lines, 'MX Beam B' the
    grid and the halo, toward 'MX Hot' at the corners and on the kick."""
    x, y = _xy(q)
    x = x + q['sn'] * 0.14 + (s.hash(s.floor(y * 45.0), s.floor(q['b'] * 24.0)) - 0.5) * q['h'] * 0.035
    p = s.vec(x, y, 0.0)
    fk = s.val('MX Solid Size', 1.2) * (q['k'] * 0.12 + 1.0) * VDIST
    bw = s.val('MX Beam Width', 0.016)
    bw_in = bw * 0.35
    cy0 = 0.75
    ay = q['tk'] * HALF_PI + 0.4
    ax = s.sin(q['bar'] * (math.pi * 0.5)) * 0.25 + 0.42
    cube = [_project(s, v, ay, ax, fk, cy0) for v in CUBE]
    octa = [_project(s, (v[0] * 0.95, v[1] * 0.95, v[2] * 0.95), ay * -0.5 + 0.3, ax * 0.7 + 0.2, fk, cy0)
            for v in OCTA]
    lines, dmin, d2min = None, None, None
    for verts, edges_, k_ in ((cube, CUBE_E, 1.0), (octa, OCTA_E, 0.8)):
        pa = [_vm(s, 'SUBTRACT', p, v[0]) for v in verts]        # (from each corner to here)
        for i, j in edges_:
            ba = _vm(s, 'SUBTRACT', verts[j][0], verts[i][0])
            h = _clamped(_vm(s, 'DOT_PRODUCT', pa[i], ba) / _vm(s, 'DOT_PRODUCT', ba, ba))
            d = _vm(s, 'DISTANCE', pa[i], _vm(s, 'SCALE', ba, scale=h))
            dep = _clamped(s.m('MULTIPLY_ADD', verts[i][1] + verts[j][1], -0.25, 0.5))
            ln = s.smooth(bw, bw_in, d) * s.m('MULTIPLY_ADD', dep, 0.55 * k_, 0.45 * k_)
            lines = ln if lines is None else s.max(lines, ln)
            dmin = d if dmin is None else s.min(dmin, d)
        for pv in pa:
            d2 = _vm(s, 'DOT_PRODUCT', pv, pv)
            d2min = d2 if d2min is None else s.min(d2min, d2)
    halo = s.exp(dmin / -(bw * 7.0)) * 0.22
    dots = s.exp(d2min / -(bw * bw * 6.0))
    # (the ground: a plane 1.6 below the eye seen to the horizon at y = -1.6 - depth z = 1.6 / (horizon - y), across
    # X = x z / 4 - lines every 2 of depth flowing toward you one a beat, and every 2 across, each a fixed width on
    # screen (the depth's spacing over its slope z^2 / 1.6), fading into the distance)
    hy = -1.6
    dh = s.max(hy - y, 0.001)
    below = s.gt(hy - y, 0.0)
    zz = 1.6 / dh * 4.0
    dzs = s.abs(s.fract((zz - s.fract(q['b']) * 2.0) * 0.5 + 0.5) - 0.5) * 2.0
    gxs = s.abs(s.fract(x * zz / 4.0 * 0.5 + 0.5) - 0.5) * 2.0
    grid = (_line(s, dzs * dh * dh / 1.6 / 4.0, bw * 0.6) + _line(s, gxs * 4.0 / zz, bw * 0.6)) * below * \
        s.clamp(6.0 / zz, 0.0, 1.0) * s.clamp(dh * 3.0, 0.0, 1.0)
    grid = s.clamp(grid, 0.0, 1.0) * (q['bass'] * 0.5 + 0.3)
    col = s.cmix(s.clamp(halo * 2.0 + grid, 0.0, 1.0) * s.lt(lines, 0.5), s.rgb('MX Beam A', '#a8fdff'),
                 s.rgb('MX Beam B', '#2f6dff'))
    col = s.cmix(s.clamp(dots * 0.8 + lines * q['k'] * 0.4, 0.0, 1.0), col, hot)
    strength = g0 * (lines * (q['k'] * 0.9 + 1.5) + halo * (q['k'] * 0.6 + 1.0) + dots * 2.0 + grid * 0.45)
    return col, strength


# ------------------------------------------------------------------------------------ ARROWS
def _charges(s, q):
    """The four charges: (x, y, pull, colour name, its hex) - the kick, the snare, the hats and the bass, each
    wandering a Lissajous path in the beats (stepping a little on every beat), pulling 0.3 + its drum x 'MX Pull'."""
    pull = s.val('MX Pull', 1.6)
    b = q['b']
    tk = q['tk']
    out = []
    for key, fx, fy, phx, phy, axx, ayy, name, hx in (
            ('k', 0.071, 0.113, 0.3, 1.1, 3.6, 1.9, 'MX Arrow Kick', '#ffb02e'),
            ('sn', 0.093, 0.061, 2.2, 0.4, 3.8, 1.7, 'MX Arrow Snare', '#ff3d8b'),
            ('h', 0.127, 0.089, 4.1, 2.9, 3.4, 2.0, 'MX Arrow Hats', '#3ff0ff'),
            ('bass', 0.053, 0.137, 5.3, 4.4, 3.9, 1.8, 'MX Arrow Bass', '#9a6bff')):
        t_ = b + tk * 0.35
        cx = s.sin(t_ * (fx * TAU) + phx) * axx
        cy = s.sin(t_ * (fy * TAU) + phy) * ayy
        out.append((cx, cy, q[key] * pull + 0.3, name, hx, q[key]))
    return out


def _draw_arrows(s, q, hot, g0):
    """x, y the screen in metres, in cells 'MX Cell Size' wide; in each a needle pointing along the pull at its
    middle F = sum over the charges of pull_i (c_i - p) / (|c_i - p|^2 + 0.35): as long as the pull is strong (0.45 to
    0.9 of a cell), a shaft 'MX Line Width' wide with a head; lit 0.35 + 1.1 x the pull's strength, in the colour of
    the charge pulling hardest; each charge a ring as big as its drum. The kick flashes the field."""
    x, y = _xy(q)
    cell = s.val('MX Cell Size', 0.42)
    lw = s.val('MX Line Width', 0.026)
    ix, iy = s.floor(x / cell), s.floor(y / cell)
    cx, cy = (ix + 0.5) * cell, (iy + 0.5) * cell
    chs = _charges(s, q)
    fx, fy = 0.0, 0.0
    col, best = s.rgb(chs[0][3], chs[0][4]), None
    rings = 0.0
    for i, (qx, qy, pull, name, hx, env) in enumerate(chs):
        dx, dy = qx - cx, qy - cy
        r2 = dx * dx + dy * dy + 0.35
        wgt = pull / r2
        fx = fx + dx * wgt
        fy = fy + dy * wgt
        if best is None:
            best = wgt
        else:
            more = s.gt(wgt, best)
            col = s.cmix(more, col, s.rgb(name, hx))
            best = s.max(best, wgt)
        ddx, ddy = x - qx, y - qy
        rr = s.sqrt(ddx * ddx + ddy * ddy)
        rings = rings + _line(s, s.abs(rr - (0.12 + env * 0.22)), lw * 1.2) * (env * 0.8 + 0.4)
    mag = s.sqrt(fx * fx + fy * fy)
    ux_, uy_ = fx / s.max(mag, 0.0001), fy / s.max(mag, 0.0001)
    strong = s.clamp(mag * 0.45, 0.0, 1.0)
    L = cell * (strong * 0.45 + 0.45)
    px_, py_ = x - cx, y - cy
    u = px_ * ux_ + py_ * uy_
    v = py_ * ux_ - px_ * uy_
    hl = L * 0.32
    shaft = _line(s, s.abs(v), lw * 0.5) * s.gt(u, L * -0.5) * s.lt(u, L * 0.5 - hl * 0.6)
    head = s.lt(s.abs(v), (L * 0.5 - u) * 0.55) * s.gt(u, L * 0.5 - hl) * s.lt(u, L * 0.5)
    arrow = s.max(shaft, head)
    col = s.cmix(s.clamp(rings, 0.0, 1.0), col, hot)
    strength = g0 * (arrow * (strong * 1.1 + 0.35) * (q['k'] * 0.7 + 1.0) + rings * 1.2)
    return col, strength


twister = _screen_surface('TWISTER', _draw_twister)
vectormon = _screen_surface('VECTORMON', _draw_vector)
arrows = _screen_surface('ARROWS', _draw_arrows)
DRAW = {'TWISTER': _draw_twister, 'VECTORMON': _draw_vector, 'ARROWS': _draw_arrows,
        'TRACESLIP': surfaces_v52.DRAW['TRACES'], 'HEXSLIP': surfaces_v52.DRAW['HEXHUD'],
        'RADARSLIP': surfaces_v52.DRAW['RADARSWEEP']}


_REG = (('DUST', dust, 'Dust', 'Points of light that add up where they crowd (MX Chaos): a fractal flame\'s glow'),
        ('CELLS', cells, 'Cells', 'A cellular automaton\'s cells as rounded phosphor dots, live ones bright, the dead '
                                  'ones\' afterglow fading (MX Automaton)'),
        ('TRACESLIP', traceslip, 'Slipped Traces', 'Circuit Traces in time slip: blocks of the board a beat or two '
                                                   'late'),
        ('HEXSLIP', hexslip, 'Echo Hex', 'Hex HUD in time slip: rings of the screen each a beat further back'),
        ('RADARSLIP', radarslip, 'Spiral Radar', 'Radar Sweep in time slip: further out, further back, so the sweep '
                                                 'curls into a spiral'),
        ('TWISTER', twister, 'Twister', 'The demo scene\'s twisting bars, a quarter turn on every beat, data scrolling '
                                        'up their faces'),
        ('VECTORMON', vectormon, 'Vector Monitor', 'A vector display\'s beam drawing turning wireframe solids over a '
                                                   'ground grid'),
        ('ARROWS', arrows, 'Arrow Field', 'A field of needles pointing where the drums, wandering the screen, pull '
                                          'them'))
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
SLIP = (('MX Slip Tint', 'Slip Tint'), ('MX Slip Flash', 'Kick Flash'))
TECH = {
    'DUST': (('MX Dust Gain', 'Brightness'), ('MX Flash White', 'Flash White')),
    'CELLS': (('MX Dot Round', 'Dot Size'), ('MX Flash White', 'Flash White')),
    'TRACESLIP': surfaces_v52.TECH['TRACES'] + SLIP,
    'HEXSLIP': surfaces_v52.TECH['HEXHUD'] + SLIP,
    'RADARSLIP': surfaces_v52.TECH['RADARSWEEP'] + SLIP,
    'TWISTER': (('MX Twist', 'Twist'), ('MX Twist Width', 'Width'), ('MX Twist Spacing', 'Spacing'),
                ('MX Line Width', 'Line Width')),
    'VECTORMON': (('MX Solid Size', 'Size'), ('MX Beam Width', 'Beam Width')),
    'ARROWS': (('MX Cell Size', 'Cell Size'), ('MX Pull', 'Pull'), ('MX Line Width', 'Line Width')),
}
for _nm, _lab in (('MX Dust A', 'Dust'), ('MX Dust B', 'Dust 2'), ('MX Cell A', 'Live Cells'),
                  ('MX Cell B', 'Afterglow'), ('MX Slip', 'Slip'), ('MX Twist A', 'Faces'),
                  ('MX Twist B', 'Faces 2'), ('MX Beam A', 'Beam'), ('MX Beam B', 'Grid'),
                  ('MX Arrow Kick', 'Kick'), ('MX Arrow Snare', 'Snare'), ('MX Arrow Hats', 'Hats'),
                  ('MX Arrow Bass', 'Bass')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
