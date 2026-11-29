"""v37: the stand-ins Bad Normals' shots need, made once when their groups are built (nothing here runs while the song
plays or renders):

  MX Suzanne       Blender's monkey (his SDF morph's second shape, the monkeys of his kaleidoscope rosettes)
  MX Hand          an open hand, palm down, the index pointing ahead (-x), about 1.2 m wrist to fingertip - a stand-in
                   for the scanned hands he downloads (his SDF morph, his pixel-sort hand); metaballs made a mesh
  MX Holo Poster   a synthwave poster for his projector hologram (violet sky, magenta haze, a neon pink triangle, a
                   chrome band, a skyline, a magenta grid) - his own was a picture he made; RGB, A 1

The objects are kept out of the scene (only the Looks that read them through Object Info show them).
"""
import math

import numpy as np

import bpy

from .bakes_v36 import _image, vnoise

HELPER_VERSION = 1


def _keep(ob):
    ob['mixxer'] = 1
    ob['mx_helper'] = HELPER_VERSION
    ob.use_fake_user = True
    return ob


def suzanne():
    ob = bpy.data.objects.get('MX Suzanne')
    if ob is not None and ob.type == 'MESH' and int(ob.get('mx_helper', 0)) == HELPER_VERSION:
        return ob
    import bmesh
    me = bpy.data.meshes.new('MX Suzanne')
    bm = bmesh.new()
    bmesh.ops.create_monkey(bm)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=1.0)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    if ob is None:
        ob = bpy.data.objects.new('MX Suzanne', me)
    else:
        ob.data = me
    return _keep(ob)


# (palm down, the fingers toward -x, the thumb toward -y; x, y, z in metres, radii of the bones' flesh)
_FINGERS = (                       # (base, direction (yaw deg), lengths of the three bones, radius, curl deg a joint)
    ((-0.30, -0.150, 0.0), -8.0, (0.20, 0.13, 0.10), 0.052, 4.0),       # index: straight ahead, pointing
    ((-0.33, -0.045, 0.0), -1.0, (0.21, 0.14, 0.11), 0.054, 9.0),       # middle
    ((-0.31, 0.065, 0.0), 6.0, (0.19, 0.13, 0.10), 0.050, 12.0),        # ring
    ((-0.27, 0.165, 0.0), 14.0, (0.15, 0.10, 0.09), 0.044, 15.0),       # little
)


def hand():
    """An open hand from metaballs (a palm, four fingers of three bones, a thumb, the wrist), made a mesh."""
    ob = bpy.data.objects.get('MX Hand')
    if ob is not None and ob.type == 'MESH' and int(ob.get('mx_helper', 0)) == HELPER_VERSION:
        return ob
    mb = bpy.data.metaballs.new('MX Hand Balls')
    mb.resolution = 0.018
    mb.render_resolution = 0.018
    mb.threshold = 0.6

    def capsule(a, b, r):
        a, b = np.array(a, float), np.array(b, float)
        e = mb.elements.new(type='CAPSULE')
        mid = (a + b) / 2.0
        d = b - a
        L = float(np.linalg.norm(d))
        e.co = tuple(mid)
        e.size_x = L / 2.0
        e.radius = r * 2.05
        yaw = math.atan2(d[1], d[0])
        pitch = math.atan2(d[2], math.hypot(d[0], d[1]))
        from mathutils import Euler
        e.rotation = Euler((0.0, -pitch, yaw)).to_quaternion()
        e.stiffness = 2.2
        return e
    pal = mb.elements.new(type='ELLIPSOID')        # the palm
    pal.co = (0.0, 0.0, 0.0)
    pal.size_x, pal.size_y, pal.size_z = 0.26, 0.21, 0.045
    pal.radius = 0.2
    pal.stiffness = 2.0
    capsule((0.12, 0.0, 0.0), (0.55, 0.0, 0.0), 0.11)                    # the wrist into the forearm
    capsule((-0.05, -0.09, -0.005), (0.18, -0.07, 0.0), 0.075)          # the palm's heel, filled out
    capsule((-0.05, 0.09, -0.005), (0.18, 0.08, 0.0), 0.075)
    for (bx, by, bz), yaw, lens, r, curl in _FINGERS:
        p = np.array((bx, by, bz))
        ang_y, ang_p = math.radians(180.0 + yaw), 0.0
        for k, L in enumerate(lens):
            ang_p -= math.radians(curl)
            d = np.array((math.cos(ang_y) * math.cos(ang_p), math.sin(ang_y) * math.cos(ang_p), math.sin(ang_p)))
            q = p + d * L
            capsule(p, q, r * (1.0 - 0.1 * k))
            p = q
    # the thumb: out from the palm's side toward -y, forward and a little down
    p = np.array((0.06, -0.17, -0.02))
    for L, yaw, pitch, r in ((0.13, 235.0, -10.0, 0.068), (0.12, 205.0, -8.0, 0.06), (0.09, 195.0, -6.0, 0.055)):
        d = np.array((math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)),
                      math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch))))
        q = p + d * L
        capsule(p, q, r)
        p = q
    tmp = bpy.data.objects.new('MX Hand Balls', mb)
    coll = bpy.data.collections.new('MX Hand Tmp')
    bpy.context.scene.collection.children.link(coll)
    coll.objects.link(tmp)
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), depsgraph=dg)
    finally:
        bpy.data.objects.remove(tmp)
        bpy.data.metaballs.remove(mb)
        bpy.data.collections.remove(coll)
    me.name = 'MX Hand'
    for p in me.polygons:
        p.use_smooth = True
    if ob is None:
        ob = bpy.data.objects.new('MX Hand', me)
    else:
        ob.data = me
    return _keep(ob)


def poster():
    """-> his projector's picture (a synthwave poster), packed."""
    name = 'MX Holo Poster'
    img = bpy.data.images.get(name)
    if img is not None and int(img.get('mx_helper', 0)) == HELPER_VERSION:
        return img
    W, H = 690, 540
    y, x = np.mgrid[0:H, 0:W].astype(np.float64)
    u, v = x / (W - 1), 1.0 - y / (H - 1)                  # (v up)
    hz = 0.42                                              # (the horizon)
    sky = np.zeros((H, W, 3))
    t = np.clip((v - hz) / (1.0 - hz), 0.0, 1.0)[..., None]
    sky[:] = (1 - t) * np.array((0.95, 0.18, 0.62)) + t * np.array((0.12, 0.04, 0.32))        # magenta haze to violet
    haze = np.exp(-((v - hz) / 0.07) ** 2)[..., None]
    sky += haze * np.array((1.0, 0.45, 0.8)) * 0.6
    # the sun: a disc cut by bars, low on the horizon
    cx, cy, R = 0.5, hz + 0.17, 0.15
    d = np.hypot((u - cx) * W / H, v - cy)
    bars = (np.mod((v - hz) * 40.0, 1.0) > np.clip((cy - v) * 6.0, 0.0, 0.85)) | (v > cy)
    sun = (d < R) & bars & (v > hz)
    sunc = (1 - np.clip((v - (cy - R)) / (2 * R), 0, 1))[..., None] * np.array((1.0, 0.25, 0.55)) + \
        np.clip((v - (cy - R)) / (2 * R), 0, 1)[..., None] * np.array((1.0, 0.85, 0.3))
    sky = np.where(sun[..., None], sunc, sky)
    # the neon triangle: its outline
    tri = np.array(((0.5, hz + 0.43), (0.27, hz + 0.02), (0.73, hz + 0.02)))

    def seg_d(p0, p1):
        px, py = (u - p0[0]) * W / H, v - p0[1]
        dx, dy = (p1[0] - p0[0]) * W / H, p1[1] - p0[1]
        h = np.clip((px * dx + py * dy) / (dx * dx + dy * dy), 0.0, 1.0)
        return np.hypot(px - dx * h, py - dy * h)
    td = np.minimum(np.minimum(seg_d(tri[0], tri[1]), seg_d(tri[1], tri[2])), seg_d(tri[2], tri[0]))
    neon = np.exp(-(td / 0.006) ** 2)[..., None] * np.array((1.0, 0.35, 0.95)) * 1.6 + \
        np.exp(-(td / 0.03) ** 2)[..., None] * np.array((0.9, 0.2, 0.8)) * 0.5
    img_rgb = sky + neon * (v > hz - 0.02)[..., None]
    # the skyline: blocks of dark violet along the horizon with lit windows
    sk = vnoise(u * 60.0, np.zeros_like(u), 1.0, 7.0, octaves=1)
    bh = 0.03 + 0.11 * np.floor(sk * 6.0) / 6.0
    city = (v > hz) & (v < hz + bh)
    win = (np.mod(u * W / 5.0, 1.0) < 0.4) & (np.mod((v - hz) * H / 6.0, 1.0) < 0.45) & \
        (vnoise(np.floor(u * W / 5.0), np.floor((v - hz) * H / 6.0), 1.0, 9.0, octaves=1) > 0.6)
    img_rgb = np.where(city[..., None], np.array((0.06, 0.02, 0.12)) + win[..., None] * np.array((1.0, 0.7, 0.9)),
                       img_rgb)
    # the chrome band: a bright stripe under the horizon
    band = np.exp(-((v - (hz - 0.035)) / 0.012) ** 2)[..., None]
    img_rgb = img_rgb * (1 - band) + band * np.array((0.85, 0.9, 1.0)) * 1.3
    # the grid floor: magenta lines running to a vanishing point
    g_v = np.clip(hz - 0.06 - v, 1e-4, None)
    depth = 0.08 / g_v
    gx = (u - 0.5) * depth * 6.0
    lines = (np.abs(np.mod(gx + 0.5, 1.0) - 0.5) < 0.03 * depth) | (np.abs(np.mod(depth * 2.0, 1.0) - 0.5) > 0.44)
    floor = v < hz - 0.06
    img_rgb = np.where(floor[..., None], np.array((0.05, 0.0, 0.08)) + lines[..., None] * np.array((1.0, 0.2, 0.85)) *
                       np.clip(1.4 - g_v * 3.0, 0.2, 1.0)[..., None], img_rgb)
    rgba = np.concatenate([np.clip(img_rgb, 0.0, 4.0), np.ones((H, W, 1))], -1)
    img = _image(name, W, H, rgba[::-1].copy(), data=False)          # (Blender's rows run bottom-up)
    img['mx_helper'] = HELPER_VERSION
    return img


def hand_up():
    """The hand raised: the fingers up, the palm to the camera (-y) - his SDF morph's first shape."""
    ob = bpy.data.objects.get('MX Hand Up')
    if ob is not None and ob.type == 'MESH' and int(ob.get('mx_helper', 0)) == HELPER_VERSION:
        return ob
    from mathutils import Matrix
    me = hand().data.copy()
    me.name = 'MX Hand Up'
    me.transform(Matrix.Rotation(math.radians(90.0), 4, 'Z') @ Matrix.Rotation(math.radians(90.0), 4, 'Y'))
    me.transform(Matrix.Translation((0.0, 0.0, -0.1)))
    if ob is None:
        ob = bpy.data.objects.new('MX Hand Up', me)
    else:
        ob.data = me
    return _keep(ob)
