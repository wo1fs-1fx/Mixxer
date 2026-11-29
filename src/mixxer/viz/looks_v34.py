"""v34 Looks (round 7, and "continue studying presets we havent implemented and try to make them audio reactive"):

  CORONA_TUNNEL  Iago Mota's corona as a tunnel (round 7 on Corona Burst: "can we make some tunnel variations"): rings
                 of light down a tunnel flown toward you, each throwing hair-fine wisps in to the middle and out to the
                 walls, every hit a shell of wisps racing away into the depth, each wisp its band
  RADAR_SCOPE    an old radar HUD (round 7: "a green crt look as if its an old HUD display"): range rings and bearing
                 ticks, a sweep turning once a bar painting the bands as blips that fade after it, every kick a ping
                 racing out from the middle, the spectrum traced round the rim
"""

from . import groups_v34, surfaces_v34  # noqa: F401  (the groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours

NEW = []        # the v34 Looks, in panel order

STYLES.update({
    'CORONA_TUNNEL': ('MX CoronaTunnel', 'Corona Tunnel', 'Rings of light down a tunnel, each throwing hair-fine wisps '
                      'in and out, every hit a shell of wisps racing away into the depth'),
    'RADAR_SCOPE': ('MX RadarScope', 'Radar Scope', 'An old radar HUD: a sweep painting the bands as blips that fade '
                    'after it, every kick a ping racing out, the spectrum round the rim'),
})


def _new(artist, key):
    """The Look in its artist's section of the panel, and in NEW."""
    for title, keys in LOOK_GROUPS:
        if title == artist:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    if key not in NEW:
        NEW.append(key)


@look('CORONA_TUNNEL', 'Corona Tunnel', 'Iago Mota\'s corona as a tunnel (round 7 on Corona Burst: "can we make some '
      'tunnel variations"): rings of light every metre and a half down a tunnel flown toward you on the beat, each '
      'throwing hair-fine wisps off itself - in toward the middle and out to the walls, curling as they fly, '
      'streaming toward you - every hit a shell of wisps thrown off the rings as it races away down the tunnel (the '
      'ring d metres in shows the music of d / 50 seconds ago), each wisp its band and as fast as it is loud (Iago '
      'Mota)', 'LIGHT_SUN')
def _corona_tunnel(stems):
    lay = add_layer('CORONA_TUNNEL', 'Corona Tunnel', surface='VEIL', palette='STEEL', glow=4.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Rings': 22, 'Spacing': 1.8, 'Radius': 2.6, 'Near End': -2.0, 'Twist': 0.0,
                            'Ring Line': 1.2, 'Wisps': 20000, 'Life (s)': 1.0, 'Life Random': 0.4, 'Wisp Speed': 0.3,
                            'Band Speed': 1.2, 'Kick Push': 0.8, 'Drag': 3.0, 'Swirl': 1.3, 'Inward': 0.4,
                            'Stream': 0.4, 'Spawn': 0.3, 'Trail (s)': 0.3, 'Light Speed': 50.0, 'Light From': 0.0,
                            'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.6, 'Band Glow': 1.0, 'Curve': 1.6,
                            'Drop Glow': 0.8, 'Fade (m)': 30.0, 'Speed (rings per beat)': 0.5, 'Ease': 1.0,
                            'Thickness': 0.0028})
    _colours(lay, MX_Accent='#6fb8ff', MX_Hot='#f4fbff')
    _cam(mode=3, radius=10.0, target_z=0.4, lens=18.0)


@look('RADAR_SCOPE', 'Radar Scope', 'An old radar HUD (round 7: "a green crt look as if its an old HUD display"): a '
      'round scope of range rings and bearing ticks, a sweep turning once a bar with its glow trailing behind it, '
      'painting each bearing\'s band as blips - more and bigger the louder it was as the sweep passed, fading after '
      'it, a new place each pass - every kick a ping racing out from the middle through the rings, the spectrum '
      'traced round the rim (wo1fs\' dead terminal)', 'MESH_CIRCLE')
def _radar_scope(stems):
    lay = add_layer('RADAR_SCOPE', 'Radar Scope', surface='VEIL', palette='STEEL', glow=2.5, loc=(0.0, 0.0, 0.4),
                    inputs={'Radius': 2.4, 'Range Rings': 4, 'Sweeps per Bar': 1.0, 'Afterglow': 0.35,
                            'Persistence': 0.7, 'Blips': 3, 'Bearings': 36, 'Blip Size': 0.04, 'Pings': 18,
                            'Ping Speed': 4.0, 'Rim Trace': 0.16, 'Hit Glow': 1.6, 'Snare Hits': 0.5, 'Rest': 0.2,
                            'Band Glow': 1.0, 'Curve': 1.8, 'Drop Glow': 0.8, 'Line': 0.0045})
    _colours(lay, MX_Accent='#3aff6a', MX_Hot='#e0ffe6')
    _cam(mode=1, radius=9.5, height=0.4, target_z=0.4, lens=35.0)


_new('Iago Mota', 'CORONA_TUNNEL')
_new('wo1fs', 'RADAR_SCOPE')
ICONS.update({'CORONA_TUNNEL': 'LIGHT_SUN', 'RADAR_SCOPE': 'MESH_CIRCLE'})
CAM_BAND.update({'CORONA_TUNNEL': (-10, 10), 'RADAR_SCOPE': (-10, 25)})
CAM_FRONT.update({'CORONA_TUNNEL': 20, 'RADAR_SCOPE': 35})
