"""v26 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap() find
them like the others):

  VEIL  XVNI's aurora and Iago Mota's wisps: light with nothing behind it - the shared drive as emission added to a
        fully transparent surface, so the set shows through between the rays (blended, no reflections)
"""
from . import surfaces
from .surfaces import _T, _core, _new, _out


def veil(name, palette='SICK', glow=3.0):
    m = _new(name, 'VEIL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.3, fade=0.6, rough=1.0)
    em = t.node('ShaderNodeEmission', (600, 120))
    t.link(c['color'], em.inputs['Color'])
    t.link(c['strength'], em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (600, -80))
    add = t.node('ShaderNodeAddShader', (850, 0))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0])
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


surfaces.BUILDERS['VEIL'] = veil
if not any(k == 'VEIL' for k, _l, _d in surfaces.KINDS):
    surfaces.KINDS.append(('VEIL', 'Veil', 'XVNI / Iago Mota: glowing light with nothing behind it - the set shows '
                                           'through between the rays (auroras, wisps)'))
surfaces.LABEL['VEIL'] = 'Veil'
