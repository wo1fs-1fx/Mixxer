"""v27 Looks from the artists' skills - part d: registers the kinds of groups_v27d.py with layers.py (STYLES, ICONS),
the one-click Looks, their camera bands and their sections, and the surface they wear.

  BLOOD_MOON  XVNI: the Blood Moon (MX BloodMoon) wearing his fire card
  FIRECARD    (a surface) XVNI's fire-card flame on what marks its flames, an ember face on the rest
"""
import bpy

from . import surfaces
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .surfaces import _T, _core, _new, _out, _value

NEW = []        # the v27 Looks of this part, in panel order


# ------------------------------------------------------------------------------------ the Fire Card surface (XVNI)
def _mr(t, v, f0, f1, t0, t1, loc, interp='LINEAR'):
    n = t.node('ShaderNodeMapRange', loc, interpolation_type=interp, clamp=True)
    for key, x in (('Value', v), ('From Min', f0), ('From Max', f1), ('To Min', t0), ('To Max', t1)):
        if isinstance(x, bpy.types.NodeSocket):
            t.link(x, n.inputs[key])
        else:
            n.inputs[key].default_value = x
    return n.outputs['Result']


def _madd(t, a, b, c, loc):
    n = t.node('ShaderNodeMath', loc, operation='MULTIPLY_ADD')
    for i, x in enumerate((a, b, c)):
        if isinstance(x, bpy.types.NodeSocket):
            t.link(x, n.inputs[i])
        else:
            n.inputs[i].default_value = x
    return n.outputs[0]


def firecard(name, palette='EMBER', glow=2.4):
    """XVNI's fire card (_m_firecard, his procedural flame) as a surface, on what marks its flames (mx_flame 1, the
    card's coordinates and a seed in mx_uv): a teardrop mask of rising 4D noise (x 1.6, y 2.4 - time 0.09; W time
    0.035, scale 1.4) through his ember ramp - near black, the accent, the hot colour, a pale gold core - lit only
    where the flame is, at v^1.4 times the drive ('MX Flame'), its time stepping every second frame (on 2s,
    'MX Time'). The rest (mx_flame 0: the moon's face, or any other visualizer wearing it) is an ember face: the
    accent warming to the hot colour at its middle, darker at its limb and in soft maria ('MX Face' its share of the
    drive). Light over nothing, blended: no reflections, no shadows."""
    m = _new(name, 'FIRECARD')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.6, gamma=1.3, fade=0.6, rough=1.0)
    k = c['knobs']
    acc, hot = k['MX Accent'], k['MX Hot']
    flame = t.attr('mx_flame', (-1500, 1100))
    at = t.node('ShaderNodeAttribute', (-2600, 700))
    at.attribute_type, at.attribute_name = 'GEOMETRY', 'mx_uv'
    sep = t.node('ShaderNodeSeparateXYZ', (-2400, 700))
    t.link(at.outputs['Vector'], sep.inputs[0])
    u, v, sd = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']
    tm = _value(t, 'MX Time', 0.0, (-2600, 400))
    # his flame
    x = t.math('MULTIPLY', t.math('SUBTRACT', u, 0.5, (-2200, 900)), 2.0, (-2050, 900))
    wdt = t.math('MAXIMUM', t.math('MULTIPLY', t.math('POWER', t.math('SUBTRACT', 1.0, v, (-2200, 750)), 0.75,
                                                      (-2050, 750)),
                                   _madd(t, t.math('MINIMUM', t.math('MULTIPLY', v, 5.0, (-2200, 600)), 1.0,
                                                   (-2050, 600)), 0.6, 0.25, (-1900, 600)), (-1750, 700)),
                 0.02, (-1600, 700))
    base = t.math('MULTIPLY', t.math('MAXIMUM', t.math('SUBTRACT', 1.0, t.math('DIVIDE', t.math('ABSOLUTE', x, None,
                                                                                                (-1900, 900)),
                                                                             wdt, (-1450, 850)), (-1300, 850)),
                                     0.0, (-1150, 850)),
                  t.math('POWER', t.math('MAXIMUM', t.math('SUBTRACT', 1.0, v, (-1450, 600)), 0.0, (-1300, 600)),
                         0.5, (-1150, 600)), (-1000, 750))
    cv = t.node('ShaderNodeCombineXYZ', (-1600, 400))
    t.link(t.math('MULTIPLY', x, 1.6, (-1800, 450)), cv.inputs['X'])
    t.link(_madd(t, v, 2.4, _madd(t, tm, -0.09, t.math('MULTIPLY', sd, 3.1, (-2050, 250)), (-1900, 300)),
                 (-1750, 350)), cv.inputs['Y'])
    nz = t.node('ShaderNodeTexNoise', (-1400, 400), noise_dimensions='4D')
    nz.inputs['Scale'].default_value = 1.4
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(cv.outputs[0], nz.inputs['Vector'])
    t.link(_madd(t, tm, 0.035, t.math('MULTIPLY', sd, 7.0, (-1800, 150)), (-1600, 200)), nz.inputs['W'])
    fv = t.math('ADD', _madd(t, base, 1.6, t.math('MULTIPLY', t.math('SUBTRACT', nz.outputs['Fac'], 0.5, (-1200, 400)),
                                                  1.9, (-1050, 400)), (-850, 600)), -0.32, (-700, 600), clamp=True)
    dark = t.mix_rgb(1.0, acc, (0.06, 0.06, 0.06, 1.0), (-700, 1000), blend='MULTIPLY')
    pale = t.mix_rgb(0.7, hot, (1.0, 0.8963, 0.5841, 1.0), (-700, 850))      # toward his core #fff3c9 (gold, not pink)
    col = t.mix_rgb(_mr(t, fv, 0.0, 0.4, 0.0, 1.0, (-550, 1100)), dark, acc, (-400, 1050))
    col = t.mix_rgb(_mr(t, fv, 0.4, 0.75, 0.0, 1.0, (-550, 950)), col, hot, (-250, 1000))
    fcol = t.mix_rgb(_mr(t, fv, 0.75, 1.0, 0.0, 1.0, (-550, 800)), col, pale, (-100, 950))
    alpha = _mr(t, fv, 0.03, 0.22, 0.0, 1.0, (-550, 650), 'SMOOTHSTEP')
    fl_k = _value(t, 'MX Flame', 0.45, (-400, 450))
    fstr = t.math('MULTIPLY', t.math('MULTIPLY', t.math('POWER', fv, 1.4, (-400, 600)), alpha, (-250, 600)),
                  t.math('MULTIPLY', c['strength'], fl_k, (-250, 450)), (-100, 550))
    # the face: unit-disc coordinates in mx_uv (x, y)
    r = t.math('SQRT', _madd(t, u, u, t.math('MULTIPLY', v, v, (-2200, -100)), (-2050, -50)), None, (-1900, -50))
    limb = _madd(t, t.math('POWER', t.math('MINIMUM', r, 1.0, (-1750, -50)), 2.5, (-1600, -50)), -0.45, 1.0,
                 (-1450, -50))
    mc = t.node('ShaderNodeCombineXYZ', (-1750, -300))
    t.link(t.math('MULTIPLY', u, 1.8, (-1900, -250)), mc.inputs['X'])
    t.link(t.math('MULTIPLY', v, 1.8, (-1900, -400)), mc.inputs['Y'])
    mc.inputs['Z'].default_value = 0.37
    mn = t.node('ShaderNodeTexNoise', (-1550, -300))
    mn.inputs['Scale'].default_value = 1.0
    mn.inputs['Detail'].default_value = 5.0
    mn.inputs['Roughness'].default_value = 0.6
    t.link(mc.outputs[0], mn.inputs['Vector'])
    maria = _mr(t, mn.outputs['Fac'], 0.42, 0.62, 1.0, 0.62, (-1350, -300), 'SMOOTHSTEP')
    edge = _mr(t, r, 0.985, 1.0, 1.0, 0.0, (-1350, -100), 'SMOOTHSTEP')
    fc = t.mix_rgb(_madd(t, limb, 0.25, -0.08, (-1200, 100)), acc, hot, (-1000, 150))
    face_k = _value(t, 'MX Face', 0.42, (-1200, -450))
    sface = t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', limb, maria, (-1150, -150)), edge, (-1000, -150)),
                   t.math('MULTIPLY', c['strength'], face_k, (-1000, -350)), (-850, -200))
    colr = t.mix_rgb(flame, fc, fcol, (200, 700))
    st = t.node('ShaderNodeMix', (200, 300), data_type='FLOAT', clamp_factor=True)
    t.link(flame, next(s for s in st.inputs if s.identifier == 'Factor_Float'))
    t.link(sface, next(s for s in st.inputs if s.identifier == 'A_Float'))
    t.link(fstr, next(s for s in st.inputs if s.identifier == 'B_Float'))
    em = t.node('ShaderNodeEmission', (450, 400))
    t.link(colr, em.inputs['Color'])
    t.link(next(s for s in st.outputs if s.identifier == 'Result_Float'), em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (450, 200))
    add = t.node('ShaderNodeAddShader', (700, 300))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0], (950, 300))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    try:                                                    # his flames on 2s (a simple driver)
        from . import scene as stage
        stage.drive(tm, 'default_value', 'floor(frame / 2) * 2', {})
    except Exception as e:
        print('Mixxer fire card:', e)
    m['mx_palette'] = palette
    return m


surfaces.BUILDERS['FIRECARD'] = firecard
if not any(k == 'FIRECARD' for k, _l, _d in surfaces.KINDS):
    surfaces.KINDS.append(('FIRECARD', 'Fire Card', "XVNI: his flame cards, from ember red to a pale gold core, "
                                                    "licking on 2s (the Blood Moon's corona); an ember face elsewhere"))
surfaces.LABEL['FIRECARD'] = 'Fire Card'
for _k in (('MX Flame', 'Flame'), ('MX Face', 'Face')):
    if _k not in surfaces.EXTRA_VALUES:
        surfaces.EXTRA_VALUES.append(_k)

# ------------------------------------------------------------------------------------ the kinds and the Looks
STYLES.update({
    'BLOOD_MOON': ('MX BloodMoon', 'Blood Moon', 'A huge ember moon low in the sky behind the stage, breathing with '
                   'the bass, ringed by flame tongues - a band each, flaring on the kick, licking on 2s (XVNI)'),
})
ICONS.update({'BLOOD_MOON': 'LIGHT_HEMI'})


def _section(artist, key):
    for title, keys in LOOK_GROUPS:
        if title == artist:
            keys.append(key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    NEW.append(key)


# ------------------------------------------------------------------------------------ XVNI
@look('BLOOD_MOON', 'Blood Moon', 'A huge ember moon low in the sky far behind the stage, its face breathing with the '
      'bass, ringed by a corona of his flame cards: a tongue a band (the lows at the top), as long as its band is '
      'loud, flaring on the kick, licking on 2s - best over the Paleblood Skyline (XVNI)', 'LIGHT_HEMI')
def _blood_moon(stems):
    from . import envs
    try:
        from .envs_v27 import MOON                  # where the Paleblood Skyline leaves room for it
    except Exception:
        MOON = {'loc': (0.0, 85.0, 19.0), 'radius': 14.0}
    lay = add_layer('BLOOD_MOON', 'Blood Moon', surface='FIRECARD', palette='EMBER', glow=2.4, loc=MOON['loc'],
                    inputs={'Radius': MOON['radius'], 'Segments': 96, 'Breath': 0.04, 'Tongues': 56, 'Length': 0.12,
                            'Band Length': 0.5, 'Width': 0.5, 'Curve': 1.5, 'Kick Flare': 0.35, 'Lick': 0.6,
                            'Turn (turns per bar)': 0.01})
    lay.visible_shadow = False                      # (light over nothing: a moon-rim sun behind it shades nothing)
    _cam(mode=1, radius=10.5, height=-0.4, target_z=1.2, lens=24.0)
    sc = bpy.context.scene
    c = envs.ctrl()
    if sc.get('mx_env') == 'PALEBLOOD' and c is not None and 'moon' in c.keys():    # this is the set's moon now
        c['moon'] = 0.0
        c.update_tag()


_section('XVNI', 'BLOOD_MOON')
CAM_BAND.update({'BLOOD_MOON': (-10, 25)})
CAM_FRONT.update({'BLOOD_MOON': 40})
