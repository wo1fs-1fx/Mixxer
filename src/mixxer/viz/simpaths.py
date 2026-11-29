"""The paths the Sim Lab effects follow, as data meshes the geometry nodes read (like the song's MX_DATA_* meshes).

    MX_FX_Attractors   16384 points; p_<name> (position: centred, inside a unit sphere) and n_<name> (a normal that
                       turns as little as it can along the path) for
                       each strange attractor: lorenz aizawa thomas halvorsen rossler dadras sprott
    MX_FX_Pendulums    24 x 7200 points; pend: the lower bob of 24 double pendulums let go a ten-thousandth of a
                       radian apart, 120 times a second for 60 s (pendulum p, sample k at p * 7200 + k)

Made once from assets/sim_paths.npz (build/make_simpaths.py precomputes it with numpy) when an effect that needs them
is added; saved with the file, so playing and rendering run no Python.
"""
import os

import bpy
import numpy as np

VERSION = 2                    # 2: the attractors' normals turn as little as they can (no flips)
ATTRACTORS = ['lorenz', 'aizawa', 'thomas', 'halvorsen', 'rossler', 'dadras', 'sprott']
LABELS = ['Lorenz', 'Aizawa', 'Thomas', 'Halvorsen', 'Rossler', 'Dadras', 'Sprott']
ATT_N = 16384
PEND, PEND_HZ, PEND_SECS = 24, 120, 60
ATT_OBJ, PEND_OBJ = 'MX_FX_Attractors', 'MX_FX_Pendulums'
_ASSET = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'sim_paths.npz')


def _mesh_object(name, count, vectors):
    from .. import bake
    o = bpy.data.objects.get(name)
    me = bpy.data.meshes.new(name)
    me.vertices.add(int(count))
    for an, arr in vectors.items():
        a = me.attributes.new(an, 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set('vector', np.ascontiguousarray(arr, dtype=np.float32).ravel())
    if o is None:
        o = bpy.data.objects.new(name, me)
        bake._coll(bake.DATA_COLL, hide=True).objects.link(o)
    else:
        old = o.data
        o.data = me
        if old is not None and old.users == 0:
            bpy.data.meshes.remove(old)
    me.name = name
    o.hide_render = True
    o.display_type = 'BOUNDS'
    o.hide_select = True
    o['mx_paths_version'] = VERSION
    return o


def _load():
    return np.load(_ASSET)


def attractors():
    """The attractor paths' data object (made the first time, or again after a newer version)."""
    o = bpy.data.objects.get(ATT_OBJ)
    if o is not None and o.get('mx_paths_version') == VERSION and o.data is not None and \
            len(o.data.vertices) == ATT_N:
        return o
    z = _load()
    vec = {}
    for k in ATTRACTORS:
        vec['p_' + k] = z['p_' + k]
        vec['n_' + k] = z['n_' + k]
    return _mesh_object(ATT_OBJ, ATT_N, vec)


def pendulums():
    """The double pendulums' data object."""
    o = bpy.data.objects.get(PEND_OBJ)
    n = PEND * PEND_HZ * PEND_SECS
    if o is not None and o.get('mx_paths_version') == VERSION and o.data is not None and len(o.data.vertices) == n:
        return o
    z = _load()
    return _mesh_object(PEND_OBJ, n, {'pend': z['pend']})
