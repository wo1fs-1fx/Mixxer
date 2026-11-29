"""The artists' rigs (v27): each artist's light, world, haze, ground and grade, from their skills (the values are
theirs: colours, angles, densities, view transforms; powers calibrated for EEVEE on Mixxer's stage, where the Looks
stand round the origin and the camera looks down +Y). rigs.py registers and applies them; a preset passes options
(opts) where one artist lights two kinds of scene differently (Eduard_ov's styles, a set that brings its own key).
"""
import math

from mathutils import Vector

from .materials import to_hex
from .rigs import balance, duotone, rig


# ==================================================================================== Bad Normals
@rig('BN_VFX', 'VFX Point Light', 'Bad Normals',
     "His 2022 VFX look: Filmic Medium Contrast over black, Blender's default point light up to the right (1800 W) "
     'breathing with the kick, his grey world only in the reflections; wisps and volumes pure emission')
def _bn_vfx(R):
    c = R.center
    R.world(R.opt('world', '#000000'), reflect=('#404040', 0.5),   # (v37: his grey world #404040 when asked,
            ambient=R.opt('ambient'))                               # lighting it from all round when asked)
    R.knob('key_light', 1.0, 0.0, 4.0, 'The point light (x its power)')
    R.point('Key', '#ffffff', R.opt('key_W', 1800.0), (c.x + 4.08, c.y + 1.01, c.z + 5.90), radius=0.1, ch='kick',
            rest=0.8, react=0.35)
    if R.opt('ground'):                             # (v33: his shock domes stand on a dark glossy floor)
        R.ground('#050506', rough=0.12, z=R.opt('floor', -1.0))
    R.grade(view='Filmic', look='Medium Contrast', exposure=R.opt('exposure', 0.0), glare='Bloom', bloom=0.3,
            threshold=0.9, size=0.6, saturation=1.0, vignette=0.3, grain=0.12, dispersion=0.006)


@rig('BN_STUDIO', 'Studio Lights', 'Bad Normals',
     'His studio pieces and graphic mograph (v37): the view transform the piece wants - Filmic for his sims and '
     'sculpts, AgX for the luminous studio, Khronos PBR Neutral for the graphic pieces so picked colours render as '
     'picked - a flat world of its colour (or his radial backdrop), its soft area lights (the key breathing with the '
     'kick), his default point light when asked, a floor when asked')
def _bn_studio(R):
    c = R.center
    R.world(R.opt('world', '#121214'), reflect=R.opt('reflect'), radial=R.opt('radial'), ambient=R.opt('ambient'))
    for i, a in enumerate(R.opt('areas', ()) or ()):
        d = dict(a)
        kn = 'key_light' if i == 0 else 'fill_light'
        R.knob(kn, 1.0, 0.0, 4.0, 'The key area light (x its power)' if i == 0 else 'The other area lights (x their '
               'power)')
        R.area(d.get('name', 'Area%d' % i), d.get('color', '#ffffff'), d.get('W', 500.0),
               R.from_camera(d.get('az', 0.0), d.get('el', 30.0), d.get('dist', 6.0)), aim=c, size=d.get('size', 2.0),
               knob=kn, ch=d.get('ch'), rest=d.get('rest', 1.0), react=d.get('react', 0.0), fog=0.0,
               spec=d.get('spec', 1.0), shadow=d.get('shadow', True))
    if R.opt('point_W'):                            # (his 2022 default point light)
        R.knob('point_light', 1.0, 0.0, 4.0, 'The point light (x its power)')
        R.point('Key', '#ffffff', R.opt('point_W'), (c.x + 4.08, c.y + 1.01, c.z + 5.90), radius=0.1,
                knob='point_light', ch='kick', rest=0.8, react=0.35)
    pts_ = R.opt('points', ()) or ()                # (v38: lights of the preset's own - a glow's light on the
    if pts_:                                         # floor round it: colour, W, place, channel, rest, react)
        R.knob('glow_light', 1.0, 0.0, 4.0, 'The lights of the piece\'s own glow (x their power)')
    for i, b in enumerate(pts_):
        d = dict(b)
        at = d.get('at', (0.0, 0.0, 0.5))
        R.point(d.get('name', 'Glow%d' % i), d.get('color', '#ffffff'), d.get('W', 100.0),
                (c.x + at[0], c.y + at[1], c.z + at[2]), radius=d.get('radius', 0.3), knob='glow_light',
                ch=d.get('ch', 'kick'), rest=d.get('rest', 0.8), react=d.get('react', 0.4),
                shadow=d.get('shadow', False))
    if R.opt('ground'):                             # (v38: a square of his - a plane of its size - when asked)
        R.ground(R.opt('ground_color', '#2a2c31'), rough=R.opt('ground_rough', 0.5), z=R.opt('floor', -1.0),
                 size=R.opt('ground_size', 90.0), center=R.opt('ground_center', (0.0, 18.0)))
    R.grade(view=R.opt('view', 'Filmic'), look=R.opt('look', 'Medium Contrast'), exposure=R.opt('exposure', 0.0),
            glare='Bloom', bloom=R.opt('bloom', 0.25), threshold=R.opt('threshold', 0.9), size=0.6, saturation=1.0,
            vignette=R.opt('vignette', 0.3), grain=R.opt('grain', 0.06), dispersion=0.004)


@rig('BN_PAINT', 'Painterly Spot', 'Bad Normals',
     'His painterly motion: AgX with no look over a near-black world (#010102), one soft-edged spot of 1800 W at 38 '
     'degrees from up on the left and a small area light low off the right side; 50 mm')
def _bn_paint(R):
    c = R.center
    R.world('#010102', reflect=('#2a2c33', 0.35))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The spot (x its power)')
    R.spot('Key', '#fff6ec', R.opt('key_W', 1800.0), R.from_camera(-38, 46, 8.0), aim=c, cone=38.0, blend=0.8,
           radius=0.25, ch='kick', rest=0.85, react=0.3)
    R.knob('fill_light', 1.0, 0.0, 4.0, 'The small area light at the side')
    R.area('Fill', '#dfe6ff', 600.0, R.from_camera(78, 12, 3.6), aim=c, size=1.0, knob='fill_light', ch='bass',
           rest=0.75, react=0.45, fog=0.0, shadow=False)
    R.grade(view='AgX', look='None', exposure=R.opt('exposure', -0.1), glare='Bloom', bloom=0.25, threshold=0.9,
            size=0.6, saturation=1.0, vignette=0.4, grain=0.1, dispersion=0.004)


# ==================================================================================== CGMatter
@rig('CGM_STUDIO', 'Dark Studio', 'CGMatter',
     'A near-black world where the emission and the bloom carry the picture, one soft key from up behind, a dark '
     'floor that mirrors the glow; AgX Punchy with a curve that sinks the darks and lifts the brights, a subtle wide '
     'bloom, a touch of lens fringe, grain and a vignette')
def _cgm_studio(R):
    c = R.center
    R.world('#000000', reflect=('#20232a', 0.3))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The soft key from behind (x its power)')
    R.area('Key', '#e8eeff', 450.0, R.from_camera(160, 50, 7.0), aim=c, size=3.0, ch='kick', rest=0.7, react=0.5,
           fog=0.0)
    if R.opt('ground', True):
        R.ground('#060607', rough=0.22, z=R.opt('floor', -1.6))
    R.grade(view='AgX', look='AgX - Punchy', exposure=R.opt('exposure', 0.2), curve=[(0.25, 0.19), (0.75, 0.8)],
            glare='Bloom', bloom=0.5, threshold=0.8, size=0.85, saturation=1.0, vignette=0.5, grain=0.15,
            dispersion=0.015)


@rig('CGM_LANTERN', 'Lantern Light', 'CGMatter',
     'His nested shells: one small warm-pink point light (1.5 cm across) in the middle of the shells, swelling on '
     'the kick and throwing beams out through the slots into fog (0.03); nothing else lights the room; AgX Very High '
     'Contrast')
def _cgm_lantern(R):
    # (v29: his other pieces with a light inside - the Menger Lantern, the Gyroid Core - through the options: its
    # colour, power, kick and size, the haze hanging round the piece (radial), no floor, the grade's look)
    c = R.center
    R.world('#000000')
    R.knob('lantern', 1.0, 0.0, 4.0, 'The light inside the shells (x its power)')
    R.point('Lantern', R.opt('color', to_hex((1.0, 0.7, 0.85))), R.opt('lantern_W', 520.0), c,
            radius=R.opt('radius', 0.015), knob='lantern', ch='kick', rest=1.0, react=R.opt('lantern_react', 3.0),
            fog=1.0)
    if R.opt('radial'):                             # (thickest round the light, gone 4 m out)
        R.haze(R.opt('haze', 0.1), '#ffffff', anisotropy=0.35, react=0.25, ch='bass', center=(c.x, c.y, c.z),
               size=R.opt('haze_size', (8.0, 8.0, 8.0)), radial=True)
    else:
        R.haze(R.opt('haze', 0.03), '#ffffff', anisotropy=0.35, react=0.3, ch='bass',
               center=(c.x, c.y + 3.0, c.z + 3.0), size=(28.0, 30.0, 16.0))
    if R.opt('ground', True):
        R.ground('#08080a', rough=0.55, z=R.opt('floor', -1.6))
    R.grade(view='AgX', look=R.opt('look', 'AgX - Very High Contrast'), exposure=R.opt('exposure', 0.0),
            glare='Bloom', bloom=0.4, threshold=0.85, size=0.7, saturation=1.0, vignette=R.opt('vignette', 0.5),
            grain=0.12, dispersion=0.012, volshadows=True)


@rig('CGM_CRT', 'Screen Glow', 'CGMatter',
     'His screens and CRTs: a black world and no lights (the glyphs are the light), bloom at a low threshold, a cool '
     'tint, lens fringe, grain and a vignette; AgX Punchy')
def _cgm_crt(R):
    R.world('#000000')
    balance(gain=(0.95, 1.0, 1.06))
    R.grade(view='AgX', look='AgX - Punchy', exposure=R.opt('exposure', 0.5), glare='Bloom', bloom=0.6,
            threshold=0.7, size=0.75, saturation=1.0, vignette=0.55, grain=0.2, dispersion=0.02)


# ==================================================================================== Cinematic Cookie
@rig('CC_TWOTONE', 'Two Tones', 'Cinematic Cookie',
     'His films: two tones and black - AgX Medium High Contrast pulled down half a stop, teal in the shadows and warm '
     'in the lights; at the end of his light tunnel a white light shining back down it through a thin haze, flaring '
     'on the kick; a red and a blue point light when a piece wants them (his wire abstract); a wide soft glow, grain '
     'and a heavy vignette')
def _cc(R):
    c = R.center
    if R.opt('sky'):                                # (v36: his sky - a gradient with the sun's disc and glow)
        sk = dict(R.opt('sky'))
        if sk.get('planet') and 'light' not in sk['planet']:     # (the Earth lit by the same sun as the ground)
            sk['planet'] = dict(sk['planet'], light=tuple(R.from_camera(R.opt('sun_az', 30.0), R.opt('sun_el', 15.0),
                                                                         1.0, target=(0.0, 0.0, 0.0))))
        R.sky(**sk)
    else:
        R.world(R.opt('world', '#000000'), reflect=R.opt('reflect'))
    if R.opt('sun_W'):                              # (v36: his sun or moon - the moon over the sea of rooms, the low
        R.knob('sun', 1.0, 0.0, 4.0, 'The sun (x its strength)')    # sun on the moon and the painted town)
        p = R.from_camera(R.opt('sun_az', 30.0), R.opt('sun_el', 15.0), 1.0, target=(0.0, 0.0, 0.0))
        R.sun('Sun', R.opt('sun_color', '#fff1df'), R.opt('sun_W'), (-p.x, -p.y, -p.z),
              angle=R.opt('sun_angle', 1.0), knob='sun', ch=R.opt('sun_ch'), rest=R.opt('sun_rest', 1.0),
              react=R.opt('sun_react', 0.0))
    if R.opt('end_W') and R.opt('end_follow'):      # (v37, round 10 on Winding Tunnel: "the light in the middle is
        from . import layers                        # static ... track it to the tunnel+camera": a point light the
        R.knob('end_light', 1.0, 0.0, 4.0, 'The light at the end of the tunnel (x its power), on the kick')
        lamp = R.point('End', R.opt('end_color', '#f2f6ff'), R.opt('end_W'), (0.0, 0.0, -1000.0),   # Look puts at
                       radius=R.opt('end_size', 3.0) * 0.5, knob='end_light', ch='kick', rest=0.8, react=0.4,
                       fog=1.0, shadow=False)                                                    # the bent disc)
        lamp.hide_render = True
        for o in layers.layer_objects():
            m = layers.viz_mod(o)
            if m is not None and m.node_group.name == 'MX HairTunnel':
                layers.set_input(m, 'Disc Light', lamp)
    elif R.opt('end_W'):                            # (the white disc's light, shining back down the tunnel)
        R.knob('end_light', 1.0, 0.0, 4.0, 'The light at the end of the tunnel (x its power), on the kick')
        R.area('End', R.opt('end_color', '#f2f6ff'), R.opt('end_W'), (0.0, R.opt('end_at', 56.0), c.z),
               aim=(0.0, 0.0, c.z), size=R.opt('end_size', 3.0), knob='end_light', ch='kick', rest=0.8, react=0.4,
               fog=1.0, shadow=False)
    for i, b in enumerate(R.opt('lights', ()) or ()):   # (his coloured point lights: name, colour, W, at, channel)
        d = dict(b)
        R.knob('point_lights', 1.0, 0.0, 4.0, 'The coloured point lights (x their power)')
        R.point(d.get('name', 'Light%d' % i), d.get('color', '#ffffff'), d.get('W', 500.0), tuple(d.get('at', c)),
                radius=d.get('radius', 0.2), knob='point_lights', ch=d.get('ch', 'kick'), rest=d.get('rest', 0.6),
                react=d.get('react', 0.8), fog=d.get('fog', 0.5), spec=d.get('spec', 1.0))
    for i, b in enumerate(R.opt('cam_lights', ()) or ()):   # (v36: lights riding with the camera - his IES lamp
        d = dict(b)                                          # over the shoulder in the memory corridor)
        R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
        R.cam_point(d.get('name', 'Cam%d' % i), d.get('color', '#ffffff'), d.get('W', 150.0),
                    tuple(d.get('at', (0.0, 0.6, 0.4))), radius=d.get('radius', 0.25), knob='cam_lights',
                    ch=d.get('ch', 'kick'), rest=d.get('rest', 0.8), react=d.get('react', 0.4), fog=d.get('fog', 0.5),
                    shadow=d.get('shadow', True))
    if R.opt('haze', 0.01):
        R.haze(R.opt('haze', 0.01), R.opt('haze_color', '#ffffff'), anisotropy=R.opt('anisotropy', 0.5),
               react=0.3, ch='bass', center=R.opt('haze_center', (0.0, 28.0, c.z)),
               size=R.opt('haze_size', (12.0, 64.0, 12.0)))
    balance(lift=R.opt('lift', (0.97, 1.0, 1.03)), gain=R.opt('gain', (1.03, 1.0, 0.96)))
    R.grade(view=R.opt('view', 'AgX'), look=R.opt('look', 'AgX - Medium High Contrast'),
            exposure=R.opt('exposure', -0.45), glare=R.opt('glare', 'Fog Glow'), bloom=R.opt('bloom', 0.5),
            threshold=R.opt('threshold', 0.85), size=R.opt('size', 0.7), saturation=R.opt('saturation', 1.0),
            vignette=R.opt('vignette', 0.55), grain=R.opt('grain', 0.08), dispersion=R.opt('dispersion', 0.01))


# ==================================================================================== Ducky 3D
@rig('DK_TUNNEL', 'Tunnel Lights', 'Ducky 3D',
     'His tunnels: a black world and coloured point lights riding with the camera - a cold blue one at the lens, red '
     'ones ahead, the farthest much brighter - and a beacon far down the haze on the kick; AgX High Contrast, a tight '
     'bloom, grain last')
def _dk_tunnel(R):
    # (v29: each tunnel his own colours and powers - Greeble Tube one blue light ahead, Lattice Tunnel blue in the
    # depth - through the options; with none it is the Cable Throat's light, as before)
    R.world('#000000')
    R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
    if R.opt('lens_W', 40.0):
        R.cam_point('Lens', R.opt('lens_color', '#3f6dff'), R.opt('lens_W', 40.0), (0.0, 0.25, -0.6), radius=0.3,
                    knob='cam_lights', fog=0.2, shadow=False)
    if R.opt('ahead_W', 200.0):
        R.cam_point('Ahead', R.opt('ahead_color', '#ff2a12'), R.opt('ahead_W', 200.0),
                    (0.0, 0.0, -R.opt('ahead_at', 9.0)), radius=0.4, knob='cam_lights', ch='bass', rest=0.7, react=0.5,
                    fog=0.3)
    if R.opt('far_W', 1200.0):
        R.cam_point('Far', R.opt('far_color', '#ff3416'), R.opt('far_W', 1200.0), (0.0, 0.0, -R.opt('far_at', 26.0)),
                    radius=0.6, knob='cam_lights', ch='bass', rest=0.6, react=0.6, fog=0.4)
    if R.opt('beacon_W'):                           # (a tunnel set that has no beacon of its own)
        R.knob('beacon', 1.0, 0.0, 4.0, 'The beacon far down the tunnel, on the kick')
        R.cam_point('Beacon', R.opt('beacon_color', '#ff5a3a'), R.opt('beacon_W'),
                    (0.0, 0.0, -R.opt('beacon_at', 55.0)), radius=0.8, knob='beacon', ch='kick', rest=0.25, react=1.2,
                    fog=1.0, shadow=False)
    for i, b in enumerate(R.opt('bolts', ()) or ()):    # (v31: lightning in the clouds - lights that flash on a hit)
        col, W, pos, ch = b[0], b[1], b[2], b[3]
        R.cam_point('Bolt%d' % i, col, W, tuple(pos), radius=b[4] if len(b) > 4 else 2.0, knob='cam_lights', ch=ch,
                    rest=0.0, react=1.4, fog=1.0, shadow=False)
    for i, b in enumerate(R.opt('lights', ()) or ()):   # (v32: lights of the preset's own riding with the camera:
        d = dict(b)                                      # colour, W, place, the channel, rest, react, radius, fog)
        R.cam_point(d.get('name', 'Light%d' % i), d.get('color', '#ffffff'), d.get('W', 500.0),
                    tuple(d.get('at', (0.0, 0.0, -10.0))), radius=d.get('radius', 0.5), knob='cam_lights',
                    ch=d.get('ch', 'kick'), rest=d.get('rest', 0.6), react=d.get('react', 0.6), fog=d.get('fog', 0.6),
                    shadow=d.get('shadow', True))
    if R.opt('haze', 0.012):                     # (v30: clouds in it, flown through - Hyperspace Clouds)
        R.haze(R.opt('haze', 0.012), R.opt('haze_color', '#ffffff'), anisotropy=0.5, react=0.3, ch='bass',
               center=R.opt('haze_center', (0.0, 30.0, 2.0)), size=R.opt('haze_size', (30.0, 80.0, 16.0)),
               cloud=R.opt('clouds', 0.0), cloud_scale=R.opt('cloud_scale', 0.08),
               cloud_cover=R.opt('cloud_cover', 0.5), cloud_glow=R.opt('cloud_glow', 0.0),
               cloud_color=R.opt('cloud_color'), cloud_flow=R.opt('cloud_flow', 0.0))
    R.grade(view='AgX', look=R.opt('look', 'AgX - High Contrast'), exposure=R.opt('exposure', -0.1),
            gamma=R.opt('gamma', 1.0), glare=R.opt('glare', 'Bloom'), bloom=R.opt('bloom', 0.35),
            threshold=R.opt('threshold', 0.78),
            size=0.55, saturation=1.05, vignette=0.4, grain=0.2, dispersion=R.opt('dispersion', 0.02))


@rig('DK_STUDIO', 'Hidden Emitters', 'Ducky 3D',
     'His loops: a black world lit only by soft lights out of the shot - a wide cool box overhead and a warm strip '
     'low at the side - over a black glossy floor that mirrors the glow; AgX Medium High Contrast, a tight bloom, '
     'grain')
def _dk_studio(R):
    c = R.center
    R.world('#000000', reflect=('#15161a', 0.25))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The soft box overhead (x its power)')
    R.area('Top', '#cfdcff', 500.0, (c.x, c.y + 1.0, c.z + 6.0), aim=c, size=5.0, ch='kick', rest=0.8, react=0.4,
           fog=0.0)
    R.knob('fill_light', 1.0, 0.0, 4.0, 'The warm strip at the side (x its power)')
    R.area('Strip', '#ff7a4a', 260.0, R.from_camera(-95, 8, 6.0), aim=c, size=6.0, size_y=0.4, knob='fill_light',
           ch='bass', rest=0.7, react=0.6, fog=0.0)
    if R.opt('ground', True):                       # (v30: the Cable Bundle without it - his black world)
        R.ground('#020203', rough=0.1, z=R.opt('floor', -1.6))
    R.grade(view='AgX', look='AgX - Medium High Contrast', exposure=R.opt('exposure', 0.25), glare='Bloom',
            bloom=0.45, threshold=0.85, size=0.6, saturation=1.0, vignette=0.45, grain=0.15, dispersion=0.015)


# v28: the light of his single-technique pieces (each preset is one of his techniques alone, the music in it)
def _dk_grade(R, **d):
    """His grade on everything: AgX Medium High Contrast, a bloom only the emitters trigger, a barely-visible
    fringe, sensor-noise grain last; exposure nudged -0.3..+0.25. (v30: fit / jitter - his lens distortion with a
    hard edge, for a fisheye; glare - his HUD's Ghosts.)"""
    g = dict(view='AgX', look=R.opt('look', 'AgX - Medium High Contrast'), exposure=R.opt('exposure', 0.0),
             glare=R.opt('glare', 'Bloom'), bloom=R.opt('bloom', 0.45), threshold=R.opt('threshold', 0.85),
             size=R.opt('size', 0.65), saturation=1.0, vignette=R.opt('vignette', 0.35), grain=R.opt('grain', 0.14),
             dispersion=R.opt('dispersion', 0.006), distortion=R.opt('distortion', 0.0), fit=R.opt('fit', False),
             jitter=R.opt('jitter', False))
    g.update(d)
    R.grade(**g)


@rig('DK_VOID', 'Black Void', 'Ducky 3D',
     'His glowing pieces: a black world and no lights at all - the piece is the light - with a thin haze where it '
     'is a fly-through; AgX Medium High Contrast, a bloom only the emitters trigger, a barely-visible fringe, grain')
def _dk_void(R):
    R.world('#000000')
    if R.opt('haze'):                               # (a fly-through: the haze fades the far end; v32: clouds in it)
        R.haze(R.opt('haze'), R.opt('haze_color', '#cfdcff'), anisotropy=0.3, react=0.2, ch='bass',
               center=R.opt('haze_center'), size=R.opt('haze_size', (30.0, 80.0, 16.0)), cloud=R.opt('clouds', 0.0),
               cloud_scale=R.opt('cloud_scale', 0.08), cloud_cover=R.opt('cloud_cover', 0.5),
               cloud_glow=R.opt('cloud_glow', 0.0), cloud_color=R.opt('cloud_color'),
               cloud_flow=R.opt('cloud_flow', 0.0))
    _dk_grade(R)


# his board scenes' lights (cpu_board, core_ring): (name, colour, W, offset from the piece, size, spread, channel)
DK_POOLS_LAYOUTS = {
    'board': (('Key', '#ffffff', 650.0, (2.5, -4.5, 7.0), 6.0, 40.0, 'kick'),
              ('Cool', '#6fb6ff', 260.0, (-6.0, 4.0, 3.0), 4.0, 45.0, 'bass')),
    'ring': (('Key', '#fff2e0', 900.0, (-7.0, -7.0, 9.0), 5.0, 40.0, 'kick'),
             ('Cool', '#6fb6ff', 700.0, (8.0, 6.0, 8.0), 5.0, 40.0, 'bass'),
             ('Rim', '#ffd2a0', 350.0, (7.5, -6.5, 5.0), 5.0, 40.0, 'snare')),
}


@rig('DK_POOLS', 'Soft Pools', 'Ducky 3D',
     'His boards: a black world with a faint reflection so the glass reads, and his big soft area lights narrowed to '
     'pools (spread 40 degrees) - on the board a white key from up front-right and a cool blue fill low behind, '
     'turned with the board; on the ring a warm key, a cool light across from it and a warm rim; they swell a '
     'little with the kick, the bass and the snare, the glow is the piece\'s own')
def _dk_pools(R):
    import math
    from . import layers
    c = R.center
    R.world('#000000', reflect=('#b9c4d6', R.opt('reflect', 0.08)))
    look = layers.layer_objects()
    rz = look[0].rotation_euler.z if look else 0.0          # (the lights turn with the board)
    cz, sz = math.cos(rz), math.sin(rz)
    R.knob('key_light', 1.0, 0.0, 4.0, 'The soft pools of light (x their power)')
    for name, col, W, (x, y, z), size, spread, ch in DK_POOLS_LAYOUTS[R.opt('layout', 'board')]:
        p = (c.x + cz * x - sz * y, c.y + sz * x + cz * y, c.z + z)
        o = R.area(name, col, W * R.opt('power', 1.0), p, aim=c, size=size, ch=ch, rest=0.9, react=0.2, fog=0.0)
        o.data.spread = math.radians(spread)
    _dk_grade(R)


@rig('DK_SUN', 'Sun Key', 'Ducky 3D',
     'His ring cascade: one warm sun from front-right above with a wide disc (16 degrees) so the highlights travel '
     'over the moving gold, a black world, almost no bloom, exposure up a little more than half a stop')
def _dk_sun(R):
    R.world('#000000', reflect=('#14110c', 0.4))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The sun (x its strength)')
    # his sun sits at (4, -6, 9): front-right above, shining back toward the piece
    R.sun('Sun', R.opt('sun_color', '#fff4e6'), R.opt('sun', 7.0), R.opt('direction', (-4.0, 6.0, -9.0)),
          angle=R.opt('angle', 16.0), ch='kick', rest=0.9, react=0.2)
    _dk_grade(R, bloom=R.opt('bloom', 0.12), threshold=1.0, size=0.5, grain=0.1, exposure=R.opt('exposure', 0.6))


@rig('DK_CONCERT', 'Concert Key', 'Ducky 3D',
     'His concert visual: a desaturated green-white key from front-right above that picks out the dark wires and '
     'node spheres, a dimmer back light, a thin haze over a black world, a little lens grit and ghosts round the '
     'bright ring, exposure up half a stop')
def _dk_concert(R):
    c = R.center
    R.world('#000000')
    R.knob('key_light', 1.0, 0.0, 4.0, 'The green-white key (x its power)')
    R.area('Key', '#d4ead9', R.opt('key_W', 900.0), R.from_camera(40, 40, 8.0), aim=c, size=3.0, ch='kick',
           rest=0.8, react=0.35, fog=0.2)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The dimmer back light (x its power)')
    R.area('Back', '#9fb4c8', R.opt('back_W', 300.0), R.from_camera(165, 30, 8.0), aim=c, size=4.0,
           knob='rim_light', ch='bass', rest=0.7, react=0.5, fog=0.2)
    R.haze(R.opt('haze', 0.006), '#ffffff', anisotropy=0.45, react=0.3, ch='bass', center=(c.x, c.y + 4.0, c.z),
           size=(30.0, 30.0, 16.0))
    # (a tight, faint bloom: the ring's kick flare is bright enough to wash the frame with a wide one)
    _dk_grade(R, glare=R.opt('glare', 'Ghosts'), bloom=R.opt('bloom', 0.15), threshold=R.opt('threshold', 0.9),
              size=R.opt('size', 0.5), distortion=0.01, dispersion=0.012, exposure=R.opt('exposure', 0.5))


@rig('DK_CORE', 'Core Light', 'Ducky 3D',
     'His plasma core: one near-point light (4 cm across) in the middle of the piece blazing on the kick, haze hanging '
     'round it (thickest at the core, gone 4 m out) with volumetric shadows so every tube cuts a god ray; nothing else '
     'lights it; AgX High Contrast')
def _dk_core(R):
    c = R.center + Vector(R.opt('offset', (0.0, 0.0, 0.0)))   # (v32: the light above a plain, Crackle Plain)
    R.world('#000000')
    R.knob('core_light', 1.0, 0.0, 4.0, 'The light in the core (x its power)')
    R.point('Core', R.opt('color', '#c995ff'), R.opt('core_W', 5000.0), c, radius=0.04, knob='core_light', ch='kick',
            rest=1.0, react=R.opt('core_react', 1.5), fog=1.0)
    R.haze(R.opt('haze', 0.14), R.opt('haze_color', '#ffffff'), anisotropy=0.35, react=0.25, ch='bass',
           center=(c.x, c.y, c.z), size=R.opt('haze_size', (8.0, 8.0, 8.0)), radial=R.opt('radial', True),
           cloud=R.opt('clouds', 0.0), cloud_scale=R.opt('cloud_scale', 0.08), cloud_cover=R.opt('cloud_cover', 0.5),
           cloud_glow=R.opt('cloud_glow', 0.0), cloud_color=R.opt('cloud_color'), cloud_flow=R.opt('cloud_flow', 0.0))
    _dk_grade(R, look='AgX - High Contrast', bloom=0.4, threshold=0.85, size=0.7, volshadows=True)


@rig('DK_ORB', 'Orb Studio', 'Ducky 3D',
     'His plasma orb: a violet spill light inside the orb on the bass, two skinny rim strips behind it that light only '
     'the orb (drawing the glass\'s rims, never the floor), a soft key front-left for the window highlights, a dark '
     'glossy floor under it; AgX Punchy')
def _dk_orb(R):
    from . import layers
    c = R.center
    look = layers.layer_objects()
    R.world('#000000', reflect=('#0c0b14', 0.3))
    R.knob('core_light', 1.0, 0.0, 4.0, 'The plasma light inside the orb (x its power)')
    R.point('Spill', '#7a2cff', R.opt('spill_W', 60.0), c, radius=0.35, knob='core_light', ch='bass', rest=0.8,
            react=0.8, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The rim strips behind the orb (x their power)')
    for side in (-1.0, 1.0):
        p = (c.x + side * 1.9, c.y + 2.4, c.z + 0.45)
        o = R.area('Rim' + ('L' if side < 0 else 'R'), '#e8ecff', R.opt('rim_W', 260.0), p, aim=c, size=0.12,
                   size_y=3.2, knob='rim_light', ch='snare', rest=0.9, react=0.3, fog=0.0)
        if look:
            R.link(o, look)
    R.knob('key_light', 1.0, 0.0, 4.0, 'The soft key front-left (x its power)')
    R.area('Key', '#f4f1ff', R.opt('key_W', 160.0), (c.x - 3.6, c.y - 4.2, c.z + 3.4), aim=c, size=2.4, size_y=1.5,
           fog=0.0)
    if R.opt('ground', True):
        R.ground('#030305', rough=0.12, z=R.opt('floor', -1.6))
    _dk_grade(R, look='AgX - Punchy', bloom=0.5, threshold=0.9, size=0.6)


# ==================================================================================== Eduard_ov
# style: (display curve, bloom threshold / strength / size, dispersion, saturation, grain, vignette) - his table
ED_STYLES = {
    'mono': ([(0.541, 0.35)], 0.8, 0.6, 0.7, 0.008, 0.03, 0.16, 0.5),
    'tunnel': ([(0.405, 0.526)], 0.6, 0.55, 0.6, 0.03, 1.15, 0.06, 0.3),
    'reactor': ([(0.146, 0.088), (0.639, 0.829)], 0.75, 0.75, 0.75, 0.03, 0.85, 0.10, 0.45),
    'laser': (None, 0.7, 0.85, 0.8, 0.025, 0.8, 0.08, 0.45),
    'cathedral': ([(0.23, 0.123), (0.723, 0.649)], 0.6, 0.9, 0.85, 0.03, 1.2, 0.12, 0.5),
    'vj': (None, 0.8, 0.45, 0.6, 0.02, 1.0, 0.06, 0.35),
}


@rig('ED_PUNCHY', 'Punchy Grade', 'Eduard_ov',
     'His grade: AgX Punchy with a display curve for the style, colour living in the light over black, a glare '
     'bloom, radial lens fringe, his saturation, grain and vignette, and his section exposure - darker builds and '
     'breaks, the drops lifted')
def _ed(R):
    curve, thr, strength, size, disp, sat, grain, vig = ED_STYLES[R.opt('style', 'tunnel')]
    R.world('#000000')
    if R.opt('lights'):                             # (chrome that only shows by reflection: a warm key, a cool rim)
        c = Vector(R.opt('lights')) if not isinstance(R.opt('lights'), bool) else R.center
        R.knob('key_light', 1.0, 0.0, 4.0, 'The warm key from up front-left (x its power)')
        R.spot('Key', '#ffb070', R.opt('key_W', 2500.0), R.from_camera(-35, 40, 9.0, target=c), aim=c, cone=30.0,
               blend=0.7, radius=0.3, ch='kick', rest=0.7, react=0.6, fog=0.3)
        R.knob('rim_light', 1.0, 0.0, 4.0, 'The cool rim from behind right (x its power)')
        R.area('Rim', '#8fb4ff', R.opt('rim_W', 900.0), R.from_camera(150, 25, 7.0, target=c), aim=c, size=3.0,
               knob='rim_light', ch='bass', rest=0.6, react=0.6, fog=0.0)
    if R.opt('screen_W'):                           # (v35: his G6 wall lighting the hall, flaring on the kick)
        R.knob('screen_light', 1.0, 0.0, 4.0, 'The LED wall\'s light on the hall (x its power), on the kick')
        R.area('Screen', R.opt('screen_color', '#ff3a2a'), R.opt('screen_W'), tuple(R.opt('screen_at')),
               aim=tuple(R.opt('screen_aim', (0.0, 0.0, 1.8))), size=R.opt('screen_size', (9.0, 5.0))[0],
               size_y=R.opt('screen_size', (9.0, 5.0))[1], knob='screen_light', ch='kick', rest=0.6, react=0.7,
               fog=0.6, spec=0.0, shadow=True)       # (no highlight: the mirror floor shows the wall itself)
    if R.opt('haze'):
        R.haze(R.opt('haze'), R.opt('haze_color', '#ffffff'), anisotropy=0.45, react=0.3, ch='bass',
               center=R.opt('haze_center', (0.0, 16.0, 4.0)), size=R.opt('haze_size', (14.0, 44.0, 14.0)))
    if R.opt('darks'):
        balance(lift=R.opt('darks'))
    R.grade(view='AgX', look='AgX - Punchy', curve=curve, exposure=R.opt('exposure', -0.35),
            exp_drop=R.opt('exp_drop', 0.55), exp_build=R.opt('exp_build', 0.6), glare='Bloom', bloom=strength,
            threshold=thr, size=size, saturation=sat, vignette=vig, grain=grain, dispersion=disp)


# ==================================================================================== Iago Mota
@rig('IM_GLOW', 'Radial Glow', 'Iago Mota',
     'His void: no lights at all - the particles are the light - over a dark blue-violet glow in the middle of the '
     'frame easing to black at the corners, an accent glow off one edge; Filmic Medium High Contrast and his glow '
     'stack (Fog Glow)')
def _im(R):
    R.world('#000000', radial=(R.opt('centre', (0.009, 0.008, 0.028)), 0.95),
            side=R.opt('side', ((0.018, 0.006, 0.002), 1)))
    if R.opt('fill'):                               # (a faint cool fill where a Look has a dark solid: its craters)
        R.knob('fill_light', 1.0, 0.0, 4.0, 'The faint cool fill (x its power)')
        R.area('Fill', '#9fb7ff', R.opt('fill'), R.from_camera(-30, 35, 7.0), aim=R.center, size=4.0, fog=0.0,
               spec=0.4, shadow=False, knob='fill_light')
    if R.opt('core_W'):                             # (v34: a light in the middle of the piece, so it lights the smoke
        R.knob('core_light', 1.0, 0.0, 4.0, 'The light in the middle of the piece (x its power)')   # round it)
        R.point('Core', R.opt('core_color', '#ff7a2a'), R.opt('core_W'), tuple(R.opt('core_at', R.center)),
                radius=R.opt('core_radius', 0.6), knob='core_light', ch='kick', rest=0.6, react=0.8, fog=1.0,
                shadow=False)
    if R.opt('haze'):                               # (v34: his smoke - heavy fog with clouds in it, glowing from within)
        R.haze(R.opt('haze'), R.opt('haze_color', '#8a8fa8'), anisotropy=R.opt('anisotropy', 0.35), react=0.3,
               ch='bass', center=R.opt('haze_center', tuple(R.center)), size=R.opt('haze_size', (26.0, 26.0, 16.0)),
               cloud=R.opt('clouds', 0.0), cloud_scale=R.opt('cloud_scale', 0.15),
               cloud_cover=R.opt('cloud_cover', 0.5), cloud_glow=R.opt('cloud_glow', 0.0),
               cloud_color=R.opt('cloud_color'), cloud_flow=R.opt('cloud_flow', 0.0))
    R.grade(view='Filmic', look='Medium High Contrast', exposure=R.opt('exposure', 0.0), glare='Fog Glow',
            bloom=R.opt('bloom', 0.75), threshold=R.opt('threshold', 0.75), size=0.55, saturation=1.0, vignette=0.2,
            grain=0.05, dispersion=0.008)


# ==================================================================================== TheMathewFlames
@rig('MF_TOON', 'Toon Key', 'TheMathewFlames',
     'His flat anime light: the Standard view (his colours exactly, nothing bleached), an ink-dark world (#0e0818), '
     'a sun key from up front-left for the toon bands and two hard rims behind - cyan #5ff6ff and hot pink #ff3d8a - '
     'flashing on the snare; a soft bloom, a little grain and a strong vignette')
def _mf(R):
    c = R.center
    R.world(R.opt('sky', '#0e0818'), strength=1.0)
    R.knob('key_light', 1.0, 0.0, 4.0, 'The sun key (x its strength)')
    R.sun('Key', '#fff1e0', 3.0, (0.35, 0.6, -0.72), angle=1.0, ch='kick', rest=0.85, react=0.25)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The two rims behind (x their power)')
    R.spot('Rim_Cyan', '#5ff6ff', 900.0, R.from_camera(-150, 25, 9.0), aim=c, cone=40.0, blend=0.3,
           knob='rim_light', ch='snare', rest=0.5, react=1.0, fog=0.0)
    R.spot('Rim_Pink', '#ff3d8a', 900.0, R.from_camera(150, 25, 9.0), aim=c, cone=40.0, blend=0.3,
           knob='rim_light', ch='snare', rest=0.5, react=1.0, fog=0.0)
    for i, b in enumerate(R.opt('lights', ()) or ()):   # (v34: inside a tunnel - lights riding with the camera)
        d = dict(b)
        R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
        R.cam_point(d.get('name', 'Light%d' % i), d.get('color', '#ffffff'), d.get('W', 300.0),
                    tuple(d.get('at', (0.0, 0.0, -6.0))), radius=d.get('radius', 0.5), knob='cam_lights',
                    ch=d.get('ch', 'kick'), rest=d.get('rest', 0.7), react=d.get('react', 0.5), fog=d.get('fog', 0.4),
                    shadow=d.get('shadow', True))
    if R.opt('haze'):
        R.haze(R.opt('haze'), R.opt('haze_color', '#ffffff'), anisotropy=0.5, react=0.3, ch='bass',
               center=R.opt('haze_center', (0.0, 20.0, 0.4)), size=R.opt('haze_size', (14.0, 50.0, 14.0)))
    if R.opt('duotone'):
        duotone(*R.opt('duotone'))
    R.grade(view='Standard', look='None', exposure=R.opt('exposure', 0.0), glare='Bloom', bloom=R.opt('bloom', 0.35),
            threshold=R.opt('threshold', 0.8), size=0.5, saturation=1.0, vignette=0.55, grain=0.07, dispersion=0.0)


# ==================================================================================== Max Hay
@rig('MH_KEY', 'Side Key', 'Max Hay',
     'His light: start from black, one distant narrow warm spot from the side doing most of the picture through the '
     'fog, a big dim cool fill invisible to the fog and the reflections, dust in the beam; AgX with no look, teal '
     'shadows and warm highlights, a soft bloom, a touch of fringe, grain')
def _mh(R):
    c = R.center
    R.world('#000000')
    if R.opt('key', True):
        R.knob('key_light', 1.0, 0.0, 4.0, 'The side key (x its power)')
        p = R.from_camera(R.opt('key_az', -95.0), R.opt('key_el', 30.0), R.opt('key_dist', 22.0))
        if R.opt('key_at'):                         # (v35: a key from a place of the set's own - the shaft's top)
            p = R.opt('key_at')
        R.spot('Key', R.opt('key_color', '#ffcf9a'), R.opt('key_W', 15000.0), p, aim=R.opt('key_aim', c),
               cone=R.opt('key_cone', 14.0), blend=0.75, radius=0.08)
        for i, (az, el) in enumerate(R.opt('beams', [])):
            R.spot('Beam_%d' % i, '#ffd9b0', R.opt('key_W', 15000.0) * 0.22, R.from_camera(az, el, 20.0), aim=c,
                   cone=8.0, blend=0.6, radius=0.05, shadow=True)
    R.knob('fill_light', 1.0, 0.0, 4.0, 'The cool fill (x its power)')
    R.area('Fill', to_hex((0.6514, 0.7605, 1.0)), R.opt('fill_W', 200.0), R.from_camera(15, 25, 8.0), aim=c,
           size=4.0, knob='fill_light', fog=0.0, spec=0.0, shadow=False)
    if R.opt('ring'):                               # his glow ring's own light (in EEVEE the glowing ring lights
        p = R.opt('ring')                           # nothing) and its fog-only twin at 15 %
        R.knob('ring_light', 1.0, 0.0, 4.0, 'The amber light of the glowing ring (x its power), on the kick')
        R.point('Ring', to_hex((1.0, 0.4233, 0.0908)), 250.0, p, radius=0.9, knob='ring_light', ch='kick',
                rest=0.65, react=0.6, fog=0.0)
        R.point('Ring_Fog', to_hex((1.0, 0.4233, 0.0908)), 250.0 * 0.15, p, radius=0.9, knob='ring_light',
                ch='kick', rest=0.65, react=0.6, fog=1.0, diff=0.0, spec=0.0, shadow=False)
    R.haze(R.opt('haze', 0.03), R.opt('haze_color', '#ffffff'), anisotropy=0.6, react=0.3, ch='mix',
           center=R.opt('haze_center', (c.x, c.y + 4.0, 4.0)), size=R.opt('haze_size', (30.0, 34.0, 12.0)))
    if R.opt('dust', True):
        R.dust(R.opt('dust_count', 1200), width=12.0, depth=12.0, height=5.0, floor=R.opt('floor', -1.6))
    balance(lift=(0.985, 0.995, 1.02), gain=(1.0, 0.995, 0.985))
    R.grade(view='AgX', look='None', exposure=R.opt('exposure', 0.0), glare='Bloom', bloom=0.3, threshold=1.0,
            size=0.7, saturation=1.1, vignette=0.45, grain=0.03, dispersion=0.0055, volshadows=True)


# ==================================================================================== MTR Animation
@rig('MTR_SHAFT', 'Shaft of Light', 'MTR Animation',
     'His showcase light: a dark navy room, one strong cold shaft from above through haze with dust hanging in it, '
     'a teal rim from behind, a dark glossy floor reflecting the effect, a cold blue grade; AgX Medium High '
     'Contrast, bloom on every hot spot, a slight fringe at the edges')
def _mtr(R):
    c = R.center
    if R.opt('sky_grad'):                           # (v37, round 10: "a batch of 6 different cloud variations (day+
        sk = dict(R.opt('sky_grad'))                # night time not all thunder/lightning)": a sky of the hour, its
        if 'sun_dir' not in sk and R.opt('sun_W'):  # sun's disc where the sun lamp shines from)
            sk['sun_dir'] = tuple(R.from_camera(R.opt('sun_az', 30.0), R.opt('sun_el', 15.0), 1.0,
                                                target=(0.0, 0.0, 0.0)))
        R.sky(**sk)
    else:
        R.world(R.opt('sky', '#020409'), reflect=('#0b1a24', 0.5))
    if R.opt('sun_W'):                              # (and its sun, lighting the cloud bank: on the kick, if asked)
        R.knob('sun', 1.0, 0.0, 4.0, 'The sun (x its strength)')
        p = R.from_camera(R.opt('sun_az', 30.0), R.opt('sun_el', 15.0), 1.0, target=(0.0, 0.0, 0.0))
        R.sun('Sun', R.opt('sun_color', '#fff1df'), R.opt('sun_W'), (-p.x, -p.y, -p.z),
              angle=R.opt('sun_angle', 1.0), knob='sun', ch=R.opt('sun_ch'), rest=R.opt('sun_rest', 1.0),
              react=R.opt('sun_react', 0.0))
    if R.opt('shaft', True):
        R.knob('key_light', 1.0, 0.0, 4.0, 'The shaft from above (x its power)')
        R.spot('Shaft', R.opt('shaft_color', '#dfe8ff'), R.opt('shaft_W', 9000.0), (c.x + 0.6, c.y + 1.2, c.z + 10.0),
               aim=(c.x, c.y, c.z - 0.5), cone=R.opt('cone', 26.0), blend=0.35, radius=0.15, ch='kick', rest=0.8,
               react=0.35)
    if R.opt('key_W'):                              # (a set that brings the shaft's place - a storm: a cool key from
        R.knob('key_light', 1.0, 0.0, 4.0, 'The cool key from up front-left (x its power)')     # the upper left)
        R.spot('Key', '#dfe8ff', R.opt('key_W'), R.from_camera(-40, 40, 9.0), aim=c, cone=35.0, blend=0.6,
               radius=0.3, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The teal rim from behind (x its power)')
    R.area('Rim', '#5fd7ff', R.opt('rim_W', 300.0), R.from_camera(165, 20, 7.0), aim=c, size=3.0, knob='rim_light',
           ch='bass', rest=0.6, react=0.6, fog=0.0, spec=0.0)       # (no highlight: it'd stand in the glossy floor)
    if R.opt('haze', 0.018):                        # (v36: none in a storm - the cloud bank is the air)
        R.haze(R.opt('haze', 0.018), R.opt('haze_color', '#cfe2ff'), anisotropy=0.65, react=0.25, ch='bass',
               center=R.opt('haze_center'), size=R.opt('haze_size', (44.0, 60.0, 16.0)), cloud=R.opt('clouds', 0.0),
               cloud_scale=R.opt('cloud_scale', 0.08), cloud_cover=R.opt('cloud_cover', 0.5),
               cloud_glow=R.opt('cloud_glow', 0.0), cloud_color=R.opt('cloud_color'),
               cloud_flow=R.opt('cloud_flow', 0.0))
    # (v35, round 8 on Lightning Tree: the sky flashing with the strikes - lights dark between the hits, flaring on
    # them: (colour, W, place, channel); in clouds they light the cloud round the bolts)
    # (v38: a flash with no channel burns steadily - the glow at the end of the storm tunnel; flash_spec 0 keeps
    # them out of a glossy floor, where each stood as a hard white disc)
    for i, (col, W, at, ch) in enumerate(R.opt('flashes', ()) or ()):
        R.knob('flash_light', 1.0, 0.0, 4.0, 'The lightning\'s flashes (x their power), on the hits')
        R.point('Flash_%d' % i, col, W, at, radius=R.opt('flash_radius', 2.0), knob='flash_light', ch=ch, rest=0.0,
                react=1.0, fog=R.opt('flash_fog', 1.0), shadow=R.opt('flash_shadow', False),
                spec=R.opt('flash_spec', 1.0))
    # (v36, round 9: "a realistic thick storm cloud" - Neb Motion's storm cloud bank, a cold moon silvering its edges
    # between the strikes, and a light at every fresh bolt lighting the cloud round it from within)
    if R.opt('storm'):
        R.cloud_bank(**dict(R.opt('storm')))
    if R.opt('moon_W'):
        R.knob('moon', 1.0, 0.0, 4.0, 'The cold moon behind the storm (x its strength)')
        p = R.from_camera(R.opt('moon_az', 150.0), R.opt('moon_el', 35.0), 1.0, target=(0.0, 0.0, 0.0))
        R.sun('Moon', R.opt('moon_color', '#9fb2ff'), R.opt('moon_W'), (-p.x, -p.y, -p.z), angle=2.0, knob='moon',
              spec=R.opt('moon_spec', 1.0))         # (v38: 0 - no hard moon in a wet floor under a sky without one)
    if R.opt('strike_light'):
        from . import layers
        col, W, rad = R.opt('strike_light')
        R.knob('strike_light', 1.0, 0.0, 4.0, 'The light at each fresh strike, inside the cloud (x its power)')
        lamp = R.point('Strike', col, W, (0.0, 0.0, -1000.0), radius=rad, knob='strike_light', fog=1.0,
                       shadow=R.opt('strike_shadow', True), spec=R.opt('flash_spec', 1.0))
        lamp.hide_render = True                     # (only its copies at the bolts light: the Look instances it)
        for o in layers.layer_objects():
            m = layers.viz_mod(o)
            if m is not None and m.node_group.name == 'MX LightningTree':
                layers.set_input(m, 'Strike Light', lamp)
    if R.opt('dust', True):
        R.dust(900, width=10.0, depth=10.0, height=7.0, floor=R.opt('floor', -1.6))
    if R.opt('ground', True):
        R.ground('#03060a', rough=0.06, z=R.opt('floor', -1.6))
    balance(lift=(0.98, 0.99, 1.03), gain=(0.97, 1.0, 1.04))
    R.grade(view='AgX', look='AgX - Medium High Contrast', exposure=R.opt('exposure', -0.1), glare='Bloom',
            bloom=R.opt('bloom', 0.6), threshold=1.0, size=0.6, saturation=1.05, vignette=0.5, grain=0.04,
            dispersion=0.012, volshadows=bool(R.opt('shaft', True) or R.opt('storm')), **dict(R.opt('vol') or {}))


# ==================================================================================== XVNI
@rig('XV_MOON', 'Moon and Torch', 'XVNI',
     'His night: AgX High Contrast at -1 EV, a cold moon rim from behind and above, a night-blue fill from the '
     'camera side, one saturated practical low by the ground (blood red, swelling with the bass), cold fog; one '
     'dominant hue and one accent')
def _xv(R):
    c = R.center
    R.world('#020305', reflect=('#0c1020', 0.3))
    if R.opt('moon', True):
        R.knob('moon', 1.0, 0.0, 4.0, 'The moon rim from behind (x its strength)')
        p = R.from_camera(R.opt('moon_az', 165.0), R.opt('moon_el', 28.0), 1.0, target=(0.0, 0.0, 0.0))
        R.sun('Moon', '#9fb7ff', R.opt('moon_W', 2.5), (-p.x, -p.y, -p.z), angle=1.5, knob='moon')
    for i, b in enumerate(R.opt('lights', ()) or ()):   # (v35: the set's own lights riding with the camera - the
        d = dict(b)                                      # dungeon's torches ahead)
        R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
        R.cam_point(d.get('name', 'Light%d' % i), d.get('color', '#ff8a2a'), d.get('W', 60.0),
                    tuple(d.get('at', (0.0, 0.0, -4.0))), radius=d.get('radius', 0.1), knob='cam_lights',
                    ch=d.get('ch', 'mix'), rest=d.get('rest', 0.8), react=d.get('react', 0.4), fog=d.get('fog', 0.3),
                    shadow=d.get('shadow', True))
    R.knob('fill_light', 1.0, 0.0, 4.0, 'The night-blue fill from the camera side (x its power)')
    R.area('Fill', R.opt('fill', '#3a4a7a'), R.opt('fill_W', 280.0), R.from_camera(10, 12, 8.0), aim=c, size=4.0,
           spec=0.3, knob='fill_light', fog=0.0, shadow=False)
    if R.opt('practical', True):
        R.knob('practical', 1.0, 0.0, 4.0, 'The low practical light (x its power), swelling with the bass')
        R.point('Practical', R.opt('practical_color', '#b3121b'), R.opt('practical_W', 450.0),
                R.opt('practical_at', (c.x + 1.4, c.y - 0.6, -1.25)), radius=0.15, knob='practical', ch='bass',
                rest=0.35, react=1.2)
    R.haze(R.opt('haze', 0.012), R.opt('haze_color', '#b8c8ff'), anisotropy=0.55, react=0.4, ch='mix',
           center=R.opt('haze_center'), size=R.opt('haze_size', (44.0, 60.0, 16.0)))
    if R.opt('halo'):                               # v28: a cold halo behind the moon of the Blood Moon Look
        from . import layers
        moon = next((o for o in layers.layer_objects() if o.get('mx_style') == 'BLOOD_MOON'), None)
        if moon is not None:
            m = layers.viz_mod(moon)
            rad = float(layers.get_input(m, 'Radius') or 14.0) * float(moon.scale[0])
            R.halo(moon.location, rad, '#eef2ff', R.opt('halo_strength', 0.8), inner=1.0, outer=1.75, ch='mix')
    if R.opt('ground', True):
        R.ground('#1c1b1a', rough=0.35, z=R.opt('floor', -1.6), puddles=0.6)
    R.grade(view='AgX', look='AgX - High Contrast', exposure=R.opt('exposure', -1.0), glare='Bloom', bloom=0.4,
            threshold=0.9, size=0.6, saturation=0.9, vignette=0.5, grain=0.06, dispersion=0.008)


# ==================================================================================== Neb Motion
@rig('NB_NEON', 'Neon Finish', 'Neb Motion',
     'His look: a black world where the emission does the lighting, AgX Punchy at 0 EV, bloom low and wide (threshold '
     '0.8, strength 0.6), a hair of lens dispersion, saturation 1.05, a light vignette; lamps only when he wants '
     'form - a light inside the piece (his fusion core) swelling on the kick, and 1000 W points in a coloured pair, '
     'blue above and pink below')
def _nb(R):
    c = R.center
    R.world('#000000')
    if R.opt('core_W'):
        R.knob('core_light', 1.0, 0.0, 4.0, 'The light inside the piece (x its power), on the kick')
        R.point('Core', R.opt('core_color', '#ff7a1a'), R.opt('core_W'), tuple(R.opt('core_at', tuple(c))),
                radius=R.opt('core_radius', 0.3), knob='core_light', ch='kick', rest=0.7, react=0.8, fog=1.0,
                shadow=R.opt('core_shadow', True))
    if R.opt('pair'):
        above, below = R.opt('pair')
        R.knob('pair_lights', 1.0, 0.0, 4.0, 'The coloured pair, above and below (x their power)')
        R.point('Above', above, R.opt('pair_W', 1000.0), (c.x - 2.5, c.y - 1.5, c.z + 3.2), radius=0.5,
                knob='pair_lights', ch='snare', rest=0.7, react=0.6, fog=0.3)
        R.point('Below', below, R.opt('pair_W', 1000.0), (c.x + 2.5, c.y - 1.0, c.z - 2.6), radius=0.5,
                knob='pair_lights', ch='bass', rest=0.7, react=0.6, fog=0.3)
    if R.opt('haze'):
        R.haze(R.opt('haze'), R.opt('haze_color', '#ffffff'), anisotropy=0.4, react=0.3, ch='bass',
               center=R.opt('haze_center', tuple(c)), size=R.opt('haze_size', (16.0, 16.0, 12.0)))
    if R.opt('ground'):
        R.ground('#020203', rough=0.1, z=R.opt('floor', -1.6))
    R.grade(view='AgX', look='AgX - Punchy', exposure=R.opt('exposure', 0.0), glare='Bloom', bloom=R.opt('bloom', 0.6),
            threshold=0.8, size=0.6, saturation=1.05, vignette=R.opt('vignette', 0.12), grain=0.0, dispersion=0.012)


# ==================================================================================== wo1fs
@rig('WF_SIGNAL', 'Dead Signal', 'wo1fs',
     'wo1fs\' light (v33, from their hand-off): a black world, a thin cold fog that throws the light forward '
     '(anisotropy 0.75) round one dim cold key above the camera - a chrome mark catches it, little else does - '
     'flaring on the hits; a cold rim from behind; AgX Medium High Contrast with the exposure pulled down, a hard '
     'little bloom on the brights only. The tint, the scan lines, the grille, the grain and the strobe are the Visual '
     'FX\'s (the wo1fs chains)')
def _wf_signal(R):
    c = R.center
    R.world('#000000')
    R.knob('key_light', 1.0, 0.0, 4.0, 'The cold key above the camera (x its power)')
    if R.opt('key_W', 260.0):
        R.area('Key', R.opt('key_color', '#cfe8ec'), R.opt('key_W', 260.0), R.from_camera(12, 38, 7.0), aim=c,
               size=2.5, ch='kick', rest=0.7, react=0.9, fog=0.35)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold rim from behind (x its power)')
    if R.opt('rim_W', 180.0):
        R.area('Rim', R.opt('rim_color', '#9fbcc2'), R.opt('rim_W', 180.0), R.from_camera(170, 20, 7.0), aim=c,
               size=3.0, knob='rim_light', ch='snare', rest=0.8, react=0.5, fog=0.2)
    if R.opt('lens_W') or R.opt('far_W'):               # (inside a tunnel: the lights riding with the camera)
        R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
        if R.opt('lens_W'):
            R.cam_point('Lens', R.opt('lens_color', '#cfe8ec'), R.opt('lens_W'), (0.0, 0.25, -0.6), radius=0.3,
                        knob='cam_lights', ch='kick', rest=0.8, react=0.5, fog=0.25, shadow=False)
        if R.opt('far_W'):
            R.cam_point('Far', R.opt('far_color', '#9fbcc2'), R.opt('far_W'), (0.0, 0.0, -R.opt('far_at', 26.0)),
                        radius=0.6, knob='cam_lights', ch='bass', rest=0.6, react=0.6, fog=0.4)
    for i, b in enumerate(R.opt('lights', ()) or ()):   # (a lit doorway, a lamp: the place's own practicals)
        d = dict(b)
        R.point(d.get('name', 'Lamp%d' % i), d.get('color', '#e3e9e9'), d.get('W', 60.0), tuple(d.get('at', c)),
                radius=d.get('radius', 0.3), knob='key_light', ch=d.get('ch', 'kick'), rest=d.get('rest', 0.8),
                react=d.get('react', 0.4), fog=d.get('fog', 0.4))
    if R.opt('bolts'):                                  # (their storm: lightning in the clouds on the hits)
        R.knob('cam_lights', 1.0, 0.0, 4.0, 'The lights riding with the camera (x their power)')
        for i, b in enumerate(R.opt('bolts')):
            R.cam_point('Bolt%d' % i, b[0], b[1], tuple(b[2]), radius=b[4] if len(b) > 4 else 2.0,
                        knob='cam_lights', ch=b[3], rest=0.0, react=1.4, fog=1.0, shadow=False)
    if R.opt('haze', 0.016):
        R.haze(R.opt('haze', 0.016), R.opt('haze_color', '#dfe4e4'), anisotropy=0.75, react=0.3, ch='bass',
               center=R.opt('haze_center', (c.x, c.y + 6.0, c.z)), size=R.opt('haze_size', (40.0, 60.0, 24.0)),
               cloud=R.opt('clouds', 0.0), cloud_scale=R.opt('cloud_scale', 0.08),
               cloud_cover=R.opt('cloud_cover', 0.5), cloud_glow=R.opt('cloud_glow', 0.0),
               cloud_color=R.opt('cloud_color'), cloud_flow=R.opt('cloud_flow', 0.0))
    R.grade(view='AgX', look=R.opt('look', 'AgX - Medium High Contrast'), exposure=R.opt('exposure', -0.3),
            gamma=R.opt('gamma', 1.0), glare='Bloom', bloom=R.opt('bloom', 0.3), threshold=R.opt('threshold', 0.9),
            size=0.5, saturation=1.0, vignette=0.3, grain=0.1, dispersion=0.004)


# ==================================================================================== Song Machines (v44)
# (round 16: the machines that each read a part of the music no preset drew before - each its own room)
@rig('SM_STREET', 'Night Street', 'Song Machines',
     'Step City\'s night (v44): a black world with a deep-blue sky caught in the dark glass, a cold moonlight from '
     'high over the far end of the street raking the roofs and the far faces, a warm street lamp riding a little '
     'ahead of you low over the street, brighter on the kick, a thin cold haze down the street swallowing the far '
     'city; AgX Medium High Contrast, a tight bloom on the roofs')
def _sm_street(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('sky', '#0b1426'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The moonlight over the far street (x its strength)')
    R.sun('Moon', R.opt('moon_color', '#a9c1ff'), R.opt('moon', 1.2), R.opt('direction', (0.25, -1.0, -0.55)),
          angle=3.0, ch='bass', rest=0.9, react=0.15)
    R.knob('cam_lights', 1.0, 0.0, 4.0, 'The street lamp riding with you (x its power)')
    if R.opt('lamp_W', 160.0):
        R.cam_point('Lamp', R.opt('lamp_color', '#ffb070'), R.opt('lamp_W', 160.0), (0.0, -0.8, -7.0), radius=0.4,
                    knob='cam_lights', ch='kick', rest=0.7, react=0.5, fog=0.4)
    if R.opt('haze', 0.01):
        R.haze(R.opt('haze', 0.01), R.opt('haze_color', '#9fb2ff'), anisotropy=0.4, react=0.2, ch='bass',
               center=(c.x, c.y + 60.0, c.z + 6.0), size=(50.0, 150.0, 30.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.4), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0))


@rig('SM_VALLEY', 'Valley Haze', 'Song Machines',
     'Stem Ranges\' air (v44): Isoline Canyon\'s - a black world and no lights at all (the contour lines are the '
     'light), a thin cold haze down the valley that fades the far ranges, a little on the bass; AgX Medium High '
     'Contrast, a bloom the lines trigger, a fringe and the lens jitter')
def _sm_valley(R):
    R.world('#000000')
    if R.opt('haze', 0.01):
        R.haze(R.opt('haze', 0.01), R.opt('haze_color', '#cfdcff'), anisotropy=0.3, react=0.2, ch='bass',
               center=R.opt('haze_center', (0.0, 50.0, 0.0)), size=R.opt('haze_size', (60.0, 110.0, 24.0)))
    _dk_grade(R, bloom=R.opt('bloom', 0.5), threshold=R.opt('threshold', 0.8), dispersion=R.opt('dispersion', 0.012),
              jitter=R.opt('jitter', True))


@rig('SM_LAMP', 'Brass Lamp', 'Song Machines',
     'Tempo Orrery\'s study (v44): a black world with a warm reflection for the brass, one warm lamp above the orrery '
     'and to the left so the rails and arms shine as the camera goes round, brighter on the kick, a cold rim low '
     'behind it catching the planets\' edges on the snare; AgX Medium High Contrast, a bloom on the rings of light')
def _sm_lamp(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#1c140a'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The lamp above the orrery (x its power)')
    lamp = R.area('Lamp', R.opt('lamp_color', '#ffdcaa'), R.opt('lamp_W', 1500.0), (c.x - 3.0, c.y - 2.0, c.z + 9.0),
                  aim=c, size=2.2, ch='kick', rest=0.9, react=0.25, fog=0.2)
    lamp.data.shape = 'DISK'                         # (a round lamp: its reflection in the dial a round one)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold rim behind it (x its power)')
    rim = R.area('Rim', R.opt('rim_color', '#9cb8ff'), R.opt('rim_W', 700.0), (c.x + 6.0, c.y + 9.0, c.z + 2.5),
                 aim=c, size=4.0, knob='rim_light', ch='snare', rest=0.7, react=0.5, fog=0.0)
    rim.data.shape = 'DISK'
    _dk_grade(R, bloom=R.opt('bloom', 0.5), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0))


@rig('SM_POOL', 'Lamp over Water', 'Song Machines',
     'Suminagashi\'s room (v44): a black world, one broad soft lamp high over the basin whose reflection drifts '
     'across the dark water as the camera turns, a dim cold window far off across the room giving the water a sheen '
     'that swells with the voice; AgX Medium High Contrast, a soft bloom on the inks')
def _sm_pool(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#0c1018'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The lamp over the basin (x its power)')
    lamp = R.area('Lamp', R.opt('lamp_color', '#fff1de'), R.opt('lamp_W', 800.0), (c.x + 1.5, c.y + 2.5, c.z + 8.0),
                  aim=c, size=2.0, ch='bass', rest=0.95, react=0.1, fog=0.0)
    lamp.data.shape = 'DISK'                         # (a round lamp: a soft round sheen on the water)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold window across the room (x its power)')
    R.area('Window', R.opt('window_color', '#8fa8d8'), R.opt('window_W', 400.0), (c.x - 4.0, c.y + 14.0, c.z + 3.0),
           aim=c, size=8.0, size_y=4.0, knob='rim_light', ch='vocals', rest=0.8, react=0.3, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.3), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.1)


@rig('SM_LIGHTBOX', 'Light Box', 'Song Machines',
     'Stereo Wings\' light (v44): a black world, a hot lamp behind the wings in a thin haze so the light round them '
     'pours out past the lead in rays, flaring on the kick, and a cold key from in front and above picking out the '
     'lead cames on the snare; AgX Punchy, a wide bloom')
def _sm_lightbox(R):
    c = R.center
    R.world('#000000')
    R.knob('key_light', 1.0, 0.0, 4.0, 'The lamp behind the wings (x its power)')
    R.point('Behind', R.opt('back_color', '#ffd8a0'), R.opt('back_W', 3000.0), (c.x, c.y + 2.2, c.z + 0.2),
            radius=0.6, ch='kick', rest=0.6, react=0.7, fog=1.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold key in front (x its power)')
    R.area('Key', R.opt('key_color', '#cfe0ff'), R.opt('key_W', 300.0), R.from_camera(-20, 45, 6.0), aim=c,
           size=2.0, knob='rim_light', ch='snare', rest=0.8, react=0.3, fog=0.0)
    if R.opt('haze', 0.03):
        R.haze(R.opt('haze', 0.03), R.opt('haze_color', '#ffffff'), anisotropy=0.6, react=0.3, ch='bass',
               center=(c.x, c.y + 3.0, c.z), size=(16.0, 12.0, 10.0))
    _dk_grade(R, look='AgX - Punchy', bloom=R.opt('bloom', 0.55), threshold=R.opt('threshold', 0.8), size=0.75,
              volshadows=True)


# ==================================================================================== Song Machines (v45)
# (round 17: five more machines, each its own room)
@rig('SM_STRIPS', 'Strip Lights', 'Song Machines',
     'Ferro Bass\'s studio (v45): a black world with only a dim grey reflection, so the black fluid is all its '
     'lights - long strip lights in colour low behind the pool, a magenta one on the left on the kick, a cyan one on '
     'the right on the snare and a warm white one far behind on the bass, edging every spike in their colours, and a '
     'violet one high behind you on the hats catching the spikes\' faces; AgX Medium High Contrast, a tight bloom')
def _sm_strips(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#262c38'), 0.8))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The strip lights (x their power)')
    for name, col, W, at, ch in (
            ('Strip Kick', R.opt('kick_color', '#ff2a8a'), R.opt('kick_W', 360.0), (-3.2, 3.4, 1.4), 'kick'),
            ('Strip Snare', R.opt('snare_color', '#22d6ff'), R.opt('snare_W', 340.0), (3.3, 3.2, 1.3), 'snare'),
            ('Strip Bass', R.opt('bass_color', '#ffd9a8'), R.opt('bass_W', 600.0), (0.4, 5.0, 1.0), 'bass'),
            ('Strip Hats', R.opt('hats_color', '#9a6bff'), R.opt('hats_W', 420.0), (0.0, -5.5, 4.0), 'hats')):
        R.area(name, col, W, (c.x + at[0], c.y + at[1], c.z + at[2]), aim=c, size=R.opt('strip_len', 6.0),
               size_y=R.opt('strip_wid', 0.45), ch=ch, rest=0.7, react=0.6, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.35), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.1)


@rig('SM_RIVERNIGHT', 'River Night', 'Song Machines',
     'Stem River\'s night (v45): a black world with a deep-blue sky caught in the bands\' dark glass, a cold moon '
     'low over the far river raking along it so every ridge catches its edge, a thin cold haze far ahead swallowing '
     'the song to come; AgX Medium High Contrast, a bloom on the bright bands')
def _sm_rivernight(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('sky', '#0a1228'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The moon over the far river (x its strength)')
    R.sun('Moon', R.opt('moon_color', '#b4c6ff'), R.opt('moon', 1.0), R.opt('direction', (0.15, -1.0, -0.42)),
          angle=2.0, ch='bass', rest=0.9, react=0.15)
    if R.opt('haze', 0.008):
        R.haze(R.opt('haze', 0.008), R.opt('haze_color', '#a8b8ff'), anisotropy=0.4, react=0.2, ch='bass',
               center=(c.x, c.y + 70.0, c.z + 6.0), size=(90.0, 160.0, 30.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.45), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0))


@rig('SM_SCROLLROOM', 'Scroll Room', 'Song Machines',
     'Voice Brush\'s room (v45): a dark warm room, one broad soft lamp above the scroll whose light swells a little '
     'with the voice, a dim cool window off to the right so the wet ink catches a sheen, the edges of the table '
     'falling off into the dark; AgX Medium High Contrast, a soft vignette, no bloom to speak of')
def _sm_scrollroom(R):
    c = R.center
    R.world('#050403', reflect=(R.opt('reflect', '#1a1510'), 0.4))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The lamp over the scroll (x its power)')
    R.area('Lamp', R.opt('lamp_color', '#ffe9cc'), R.opt('lamp_W', 1800.0), (c.x - 1.0, c.y - 2.5, c.z + 7.5),
           aim=c, size=9.0, size_y=4.5, ch='vocals', rest=0.88, react=0.2, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cool window (x its power)')
    R.area('Window', R.opt('window_color', '#9fb6e0'), R.opt('window_W', 500.0), (c.x + 8.0, c.y + 4.0, c.z + 3.5),
           aim=c, size=5.0, size_y=3.0, knob='rim_light', ch='snare', rest=0.9, react=0.15, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.12), threshold=R.opt('threshold', 1.2), exposure=R.opt('exposure', -0.2),
              vignette=0.45, grain=0.1, dispersion=0.0)


@rig('SM_BLACKBOX', 'Black Box', 'Song Machines',
     'Sound Knots\' dark (v45): a black world and no lights - the beams are the light - their glow blooming wide, a '
     'faint fringe, the grain of an old scope; AgX Medium High Contrast')
def _sm_blackbox(R):
    R.world('#000000')
    _dk_grade(R, bloom=R.opt('bloom', 0.6), threshold=R.opt('threshold', 0.7), size=0.75,
              dispersion=R.opt('dispersion', 0.008), grain=0.16)


@rig('SM_GARDEN', 'Night Garden', 'Song Machines',
     'Kick Sunflower\'s night (v45): a black world with a dim green reflection, a warm low key from the left raking '
     'the florets so each seed is a little dome of light and shade, brighter on the kick, a cold rim from behind '
     'catching the petals\' edges on the snare; AgX Medium High Contrast, a bloom on the glowing florets')
def _sm_garden(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#08120a'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The warm key (x its power)')
    key = R.area('Key', R.opt('key_color', '#ffd7a0'), R.opt('key_W', 1400.0), (c.x - 6.0, c.y - 3.0, c.z + 5.0),
                 aim=c, size=3.0, ch='kick', rest=0.85, react=0.3, fog=0.0)
    key.data.shape = 'DISK'
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold rim (x its power)')
    R.area('Rim', R.opt('rim_color', '#a8c4ff'), R.opt('rim_W', 900.0), (c.x + 4.0, c.y + 7.0, c.z + 2.0), aim=c,
           size=4.0, knob='rim_light', ch='snare', rest=0.7, react=0.5, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.4), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0))


# ==================================================================================== Song Machines (v46)
# (round 18: four more machines, each its own room)
@rig('SM_PLATELAB', 'Plate Lab', 'Song Machines',
     'Chladni Plate\'s lab (v46): a black room, a warm low lamp raking across the plate from the left so every grain '
     'of sand casts its little shadow and the lines stand up in relief, brighter on the kick, a cold rim from behind '
     'on the snare catching the grains\' tops, a dim soft light from above so the black plate shows its sheen; AgX '
     'Medium High Contrast, a little bloom')
def _sm_platelab(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#14161c'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The raking lamp (x its power)')
    key = R.area('Key', R.opt('key_color', '#ffd9b0'), R.opt('key_W', 900.0), (c.x - 6.5, c.y - 1.5, c.z + 1.6),
                 aim=c, size=2.5, ch='kick', rest=0.85, react=0.35, fog=0.0)
    key.data.shape = 'DISK'
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold rim (x its power)')
    R.area('Rim', R.opt('rim_color', '#a9c2ff'), R.opt('rim_W', 500.0), (c.x + 3.5, c.y + 6.0, c.z + 2.2), aim=c,
           size=3.0, knob='rim_light', ch='snare', rest=0.75, react=0.45, fog=0.0)
    R.area('Top', R.opt('top_color', '#dfe6ff'), R.opt('top_W', 140.0), (c.x, c.y, c.z + 6.0), aim=c, size=5.0,
           knob='rim_light', ch='bass', rest=1.0, react=0.0, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.3), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.08)


@rig('SM_TESLALAB', 'Tesla Lab', 'Song Machines',
     'Tesla Coil\'s hall (v46): a black hall with a dim blue reflection, the coil\'s own violet flash - a light in its '
     'toroid that blazes on the kick and lights the floor, the posts and a thin haze round it - and a dim cold light '
     'from above so the copper and the aluminium show between the strikes; AgX Medium High Contrast, a wide bloom')
def _sm_teslalab(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#0c1020'), 0.7))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The coil\'s flash (x its power)')
    R.point('Flash', R.opt('flash_color', '#c9b8ff'), R.opt('flash_W', 2600.0), (c.x, c.y, c.z + 2.6), ch='kick',
            rest=0.08, react=1.0, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold light from above (x its power)')
    R.area('Top', R.opt('top_color', '#a9b8ff'), R.opt('top_W', 260.0), (c.x + 1.5, c.y - 2.0, c.z + 7.0), aim=c,
           size=5.0, knob='rim_light', ch='bass', rest=1.0, react=0.0, fog=0.0)
    if R.opt('haze', 0.012):
        R.haze(R.opt('haze', 0.012), R.opt('haze_color', '#c6bcff'), anisotropy=0.3, react=0.4, ch='kick',
               center=(c.x, c.y, c.z + 2.0), size=(16.0, 16.0, 8.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.7), threshold=R.opt('threshold', 0.8), exposure=R.opt('exposure', 0.0),
              grain=0.1)


@rig('SM_GALLERY', 'Gallery', 'Song Machines',
     'Kinetic Rain\'s gallery (v46): a dark hall with a dim warm reflection, a broad soft light from above the drops '
     'so each one shines, a magenta rim low behind on the kick and a cyan one on the snare catching the drops\' edges '
     'in colour, a thin haze for the light to hang in; AgX Medium High Contrast, a little bloom')
def _sm_gallery(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#2a2622'), 0.9))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The light above (x its power)')
    R.area('Above', R.opt('key_color', '#fff0dc'), R.opt('key_W', 1300.0), (c.x - 1.0, c.y - 3.0, c.z + 9.0), aim=c,
           size=6.0, size_y=4.0, ch='bass', rest=0.9, react=0.15, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The coloured rims (x their power)')
    R.area('Rim Kick', R.opt('kick_color', '#ff3a9a'), R.opt('kick_W', 1100.0), (c.x - 6.0, c.y + 6.0, c.z + 2.6),
           aim=(c.x, c.y, c.z + 2.8), size=3.0, knob='rim_light', ch='kick', rest=0.45, react=0.8, fog=0.0)
    R.area('Rim Snare', R.opt('snare_color', '#3ad8ff'), R.opt('snare_W', 1000.0), (c.x + 6.0, c.y + 5.0, c.z + 2.8),
           aim=(c.x, c.y, c.z + 2.8), size=3.0, knob='rim_light', ch='snare', rest=0.45, react=0.8, fog=0.0)
    if R.opt('haze', 0.008):
        R.haze(R.opt('haze', 0.008), R.opt('haze_color', '#ffe6cc'), anisotropy=0.5, react=0.2, ch='kick',
               center=(c.x, c.y, c.z + 3.0), size=(20.0, 20.0, 10.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.3), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.08)


@rig('SM_MACHINEHALL', 'Machine Hall', 'Song Machines',
     'Pipe Dream\'s hall (v47): a dark stage with a dim warm reflection, warm spots from above on the drums, the '
     'hi-hat, the snare and the marimba so the lacquer and the chrome shine, each a little brighter on its own '
     'instrument, another on the bank of copper pipes, a cold light behind them catching their edges, a thin haze; AgX '
     'Medium High Contrast, a little bloom')
def _sm_machinehall(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#1c1814'), 0.7))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The spots (x their power)')
    for name, at, aim, W, ch in (('Spot Drums', (0.0, -1.2, 6.5), (0.0, 0.6, 0.7), 3200.0, 'kick'),
                                 ('Spot Marimba', (0.0, -4.6, 5.0), (0.0, -1.3, 0.8), 2400.0, 'bass'),
                                 ('Spot Hats', (-3.6, 0.2, 5.6), (-2.25, 1.3, 1.4), 1400.0, 'hats'),
                                 ('Spot Snare', (3.6, 0.2, 5.6), (2.25, 1.25, 1.0), 1400.0, 'snare'),
                                 ('Spot Pipes', (0.0, 0.2, 4.2), (0.0, 3.2, 1.1), 3600.0, 'mix')):
        R.spot(name, R.opt('spot_color', '#ffe3c2'), R.opt(name.lower().replace(' ', '_') + '_W', W),
               (c.x + at[0], c.y + at[1], c.z + at[2]), (c.x + aim[0], c.y + aim[1], c.z + aim[2]), cone=40.0,
               blend=0.7, radius=0.35, ch=ch, rest=0.8, react=0.3, fog=0.5)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold light behind the pipes (x its power)')
    R.area('Back', R.opt('back_color', '#9fb8ff'), R.opt('back_W', 900.0), (c.x, c.y + 6.5, c.z + 3.6),
           aim=(c.x, c.y + 3.0, c.z + 1.2), size=4.5, knob='rim_light', ch='mix', rest=1.0, react=0.0, fog=0.0,
           spec=0.0)
    if R.opt('haze', 0.006):
        R.haze(R.opt('haze', 0.006), R.opt('haze_color', '#ffe8d0'), anisotropy=0.5, react=0.2, ch='kick',
               center=(c.x, c.y + 0.5, c.z + 3.0), size=(18.0, 18.0, 8.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.35), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.08)


@rig('SM_BACKLINE', 'Backline', 'Song Machines',
     'Speaker Wall\'s stage (v47): a black stage with a dim reflection, a hard warm light low on the left raking '
     'across the cones so every one shows its depth and its throw, a cold one from high on the right on the snare, '
     'a warm wash from the front flaring on the kick, and a haze the dust and the light hang in; AgX Medium High '
     'Contrast, a little bloom')
def _sm_backline(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#15161a'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The raking light (x its power)')
    R.spot('Rake', R.opt('key_color', '#ffd9b0'), R.opt('key_W', 3800.0), (c.x - 7.0, c.y - 2.4, c.z + 0.9),
           (c.x + 0.6, c.y, c.z + 1.1), cone=42.0, blend=0.35, radius=0.15, ch='kick', rest=0.85, react=0.3, fog=0.8)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold light and the wash (x their power)')
    R.area('Cold', R.opt('cold_color', '#a9c4ff'), R.opt('cold_W', 700.0), (c.x + 5.0, c.y - 3.0, c.z + 5.0),
           aim=(c.x, c.y, c.z + 1.2), size=2.5, knob='rim_light', ch='snare', rest=0.8, react=0.4, fog=0.3)
    R.area('Wash', R.opt('wash_color', '#ffb070'), R.opt('wash_W', 380.0), (c.x, c.y - 6.0, c.z + 2.0),
           aim=(c.x, c.y, c.z + 1.2), size=6.0, knob='rim_light', ch='kick', rest=0.25, react=1.0, fog=0.4)
    if R.opt('haze', 0.012):
        R.haze(R.opt('haze', 0.012), R.opt('haze_color', '#ffe2c4'), anisotropy=0.45, react=0.3, ch='kick',
               center=(c.x, c.y - 2.0, c.z + 2.0), size=(16.0, 12.0, 6.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.3), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              grain=0.1)


# ==================================================================================== Song Machines (v48)
# (round 20: a void for Pendulum Wave - "is it possible to have the balls hanging from something we cant see on
# screen? to make it more of a transparent/black background?" - and rooms for the new machines)
@rig('SM_VOID', 'Void', 'Song Machines',
     'Pendulum Wave\'s void (v48): pure black all round - no floor, no walls, no haze - so the machine hangs in '
     'nothing; a soft key high in front catching every steel bob\'s shine, a cold rim from behind on the left and a '
     'warm one on the right edging them, each a little brighter on its drum; a dim grey only the bobs\' reflections '
     'see; AgX Medium High Contrast, a bloom on the glowing bobs')
def _sm_void(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#1a1c22'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The key in front (x its power)')
    R.area('Key', R.opt('key_color', '#f4f0ff'), R.opt('key_W', 700.0), (c.x - 1.0, c.y - 6.0, c.z + 6.0),
           aim=(c.x, c.y, c.z + 1.4), size=5.0, size_y=2.0, ch='bass', rest=0.9, react=0.15, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The rims (x their power)')
    R.area('Rim Cold', R.opt('cold_color', '#9cc2ff'), R.opt('cold_W', 600.0), (c.x - 6.5, c.y + 5.0, c.z + 3.0),
           aim=(c.x, c.y, c.z + 1.4), size=3.0, knob='rim_light', ch='snare', rest=0.7, react=0.5, fog=0.0)
    R.area('Rim Warm', R.opt('warm_color', '#ffc49a'), R.opt('warm_W', 600.0), (c.x + 6.5, c.y + 5.0, c.z + 3.0),
           aim=(c.x, c.y, c.z + 1.4), size=3.0, knob='rim_light', ch='kick', rest=0.7, react=0.5, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.45), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0),
              vignette=R.opt('vignette', 0.25), grain=0.08)


# ==================================================================================== Song Machines (v48)
# (round 20: two more rooms, after the Void - last, so the older rooms keep their places)
@rig('SM_DISPLAY', 'Display Hall', 'Song Machines',
     'Flip Dots\' hall (v48): a black world; a warm spot from high on the left in front raking across the board, so '
     'every disc\'s face and edge catch it as it turns over, a little brighter on the kick; a cold soft fill from the '
     'right; a dim grey only the discs\' reflections see; AgX Medium High Contrast, a bloom on the bright faces')
def _sm_display(R):
    c = R.center
    aim = (c.x, c.y, c.z + 1.9)
    R.world('#000000', reflect=(R.opt('reflect', '#16171c'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The raking spot (x its power)')
    R.spot('Rake', R.opt('key_color', '#ffe8cc'), R.opt('key_W', 2600.0), (c.x - 6.5, c.y - 3.2, c.z + 5.0), aim,
           cone=55.0, blend=0.6, radius=0.4, ch='kick', rest=0.85, react=0.25, fog=0.0)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold fill (x its power)')
    R.area('Fill', R.opt('fill_color', '#a4bcff'), R.opt('fill_W', 260.0), (c.x + 5.5, c.y - 6.0, c.z + 2.4), aim,
           size=4.0, size_y=2.5, knob='rim_light', ch='snare', rest=0.8, react=0.3, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.4), threshold=R.opt('threshold', 0.9), exposure=R.opt('exposure', 0.0),
              vignette=R.opt('vignette', 0.3), grain=0.08)


@rig('SM_TANK', 'Tank Room', 'Song Machines',
     'Ripple Tank\'s room (v48): a black world; three long strip lights high beyond the far side of the tank, one '
     'above the other, so the dark water mirrors them as three bars of light the ripples break up - warm on the kick, '
     'cold on the snare, violet on the hats - and a faint grey sheen; AgX Medium High Contrast, a bloom on the crests')
def _sm_tank(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#101219'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The strip lights (x their power)')
    for name, col, W, el, ch in (('Strip Low', R.opt('low_color', '#ffd7a8'), R.opt('low_W', 520.0), 21.0, 'kick'),
                                 ('Strip Mid', R.opt('mid_color', '#a8c8ff'), R.opt('mid_W', 480.0), 29.0, 'snare'),
                                 ('Strip High', R.opt('high_color', '#c8a0ff'), R.opt('high_W', 440.0), 38.0, 'hats')):
        e = math.radians(el)
        d = R.opt('strip_dist', 10.0)
        R.area(name, col, W, (c.x, c.y + d * math.cos(e), c.z + d * math.sin(e)), (c.x, c.y, c.z),
               size=R.opt('strip_len', 11.0), size_y=R.opt('strip_wid', 0.22), ch=ch, rest=0.75, react=0.5, fog=0.0)
    _dk_grade(R, bloom=R.opt('bloom', 0.5), threshold=R.opt('threshold', 0.8), exposure=R.opt('exposure', 0.0),
              vignette=R.opt('vignette', 0.3), grain=0.08)


# ==================================================================================== Song Machines (v49)
# (round 21: two more rooms, after the Tank Room - last, so the older rooms keep their places)
@rig('SM_FACTORY', 'Factory Floor', 'Song Machines',
     'Press Line\'s floor (v49): a black world with a dim warm reflection; a warm high-bay lamp over each press, a '
     'little brighter on its drum (the kick\'s in the middle), a cold light low behind the line catching the rams\' '
     'and the blanks\' edges, a thin haze the lamps and the sparks light; AgX Medium High Contrast, a bloom on the '
     'sparks and the hot dies')
def _sm_factory(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#1a1612'), 0.6))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The lamps over the presses (x their power)')
    for name, dx, W, ch in (('Lamp Hats', -2.2, 1300.0, 'hats'), ('Lamp Kick', 0.0, 2000.0, 'kick'),
                            ('Lamp Snare', 2.2, 1500.0, 'snare')):
        R.spot(name, R.opt('lamp_color', '#ffd9a8'), R.opt(name.lower().replace(' ', '_') + '_W', W),
               (c.x + dx, c.y - 1.4, c.z + 6.5), (c.x + dx, c.y, c.z + 1.0), cone=50.0, blend=0.8, radius=0.3, ch=ch,
               rest=0.85, react=0.3, fog=0.6)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The cold light behind the line (x its power)')
    R.area('Back', R.opt('back_color', '#9fb6ff'), R.opt('back_W', 700.0), (c.x, c.y + 6.0, c.z + 2.0),
           aim=(c.x, c.y, c.z + 1.2), size=8.0, size_y=1.0, knob='rim_light', ch='mix', rest=1.0, react=0.0,
           fog=0.0)
    if R.opt('haze', 0.005):
        R.haze(R.opt('haze', 0.005), R.opt('haze_color', '#ffe4c8'), anisotropy=0.5, react=0.2, ch='kick',
               center=(c.x, c.y, c.z + 3.0), size=(16.0, 14.0, 8.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.45), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0),
              vignette=R.opt('vignette', 0.3), grain=0.1)


@rig('SM_BEACH', 'Night Beach', 'Song Machines',
     'Strandbeest\'s beach (v49): a black sky; a low cold moon far behind the beast and to the left throwing its long '
     'shadows across the sand toward you and rimming every tube, a warm lamp in front and to the right lighting its '
     'face, a little brighter on the kick, a low haze over the sand the moon glows through; AgX Medium High '
     'Contrast, a bloom on the joints and the sprays')
def _sm_beach(R):
    c = R.center
    R.world('#000000', reflect=(R.opt('reflect', '#0e1118'), 0.5))
    R.knob('key_light', 1.0, 0.0, 4.0, 'The warm lamp in front (x its power)')
    R.area('Key', R.opt('key_color', '#ffd8b0'), R.opt('key_W', 900.0), (c.x + 5.0, c.y - 6.5, c.z + 4.5),
           aim=(c.x, c.y, c.z + 1.2), size=3.0, ch='kick', rest=0.85, react=0.25, fog=0.2)
    R.knob('rim_light', 1.0, 0.0, 4.0, 'The moon behind (x its power)')
    R.area('Moon', R.opt('moon_color', '#a8c4ff'), R.opt('moon_W', 2600.0), (c.x - 7.0, c.y + 10.0, c.z + 3.2),
           aim=(c.x, c.y, c.z + 0.8), size=1.5, knob='rim_light', ch='snare', rest=0.85, react=0.25, fog=0.8)
    if R.opt('haze', 0.004):
        R.haze(R.opt('haze', 0.004), R.opt('haze_color', '#c8d6ff'), anisotropy=0.6, react=0.2, ch='bass',
               center=(c.x, c.y + 2.0, c.z + 1.5), size=(24.0, 24.0, 3.0))
    _dk_grade(R, bloom=R.opt('bloom', 0.45), threshold=R.opt('threshold', 0.85), exposure=R.opt('exposure', 0.0),
              vignette=R.opt('vignette', 0.3), grain=0.1)
