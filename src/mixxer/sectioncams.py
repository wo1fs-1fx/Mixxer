"""Section cameras: Machine Shots on the song's bars, as cameras on camera lines in the Studio, with beat lights.

A camera runs from one bar line to another (scene.mixxer_shots.blocks: b0 .. b1 in bars, free of the arrangement:
moving or splitting a section doesn't move it) and takes one of the 369 Machine Shot Lab moves, or Drum Cam, or just
beat lights on Mixxer's orbit camera, or it is an Empty Camera: a plain camera of its own with no keys at all, that
you place yourself. Every camera sits on a camera line (scene.mixxer_shots.lines, like a video track; the cameras on
one line never overlap) and lines can be grouped (scene.mixxer_shots.groups, collapsible, with a mute). Where cameras
on different lines overlap, the one that started last is on: the most recently started camera takes over, and the
earlier one comes back (where its own move is by then) when it ends; two starting together: the higher line. Muted
lines and groups are left out. Where no camera is on, Mixxer's orbit camera (resolve() gives the program).

The shot runs on the song's bars: Auto picks how many bars one lap of it takes (whatever keeps it nearest the speed it
was made at: a 90-frame shot is two bars at 128 BPM), a camera you add starts at one lap a bar (×2 / ½ halve or double
that), loops go round seamlessly, other shots start again on the downbeat, and every whip, Inverse S and beat cut keeps
its timing, scaled to the bars (shots/retime.py). Tempo changes, tempo maps and 7/8 bars included: change the tempo or
bar 1 and the keys follow; music shots go on the beat (beat_lock: counted in the song's beats). Auto Shots puts a group
of lines under the others, a camera per stretch by its pace, your favourites first (it replaces its own group only;
your own cameras stay on all through); Drum Cam for every section a group on top. Files from before camera lines: their cameras go on one line
(_migrate_lines); from before camera blocks: each section's camera becomes a camera on the section's bars first
(_migrate_blocks), so they look exactly as they did.

  Subject   the visualizers (default) or any model or logo: shots are framed on its box, its front facing the side
            Mixxer's orbit camera looks from (or its own -Y)
  Camera    CAM_MX_Shot (CAM_MX_ShotFlat for the orthographic shots, CAM_MX_ShotFisheye for the BPM Cameras'
            fisheye ones) keyed on every half frame where its cameras are on; timeline markers switch to it (or to an
            Empty Camera) and back to Mixxer's orbit camera (or the scene's own camera) after, so the viewport,
            playback and renders all cut the same way. Nothing runs at render time: plain keys.
  BPM       a camera can be a BPM Camera instead of a Machine Shot (bpmcams/: the Music Catalogue): built from the
            song's own beats for its bars (bpm_plan), so every change in motion lands on a beat at any tempo, tempo
            maps and 7/8 bars included; no laps to set: its Energy (0 to 1.5) is how busy it is.
  Lights    per camera, the hidden beat lights of round 16 (shots/beatlights.py): ring flash, strobe, tubes, halo,
            kick & snare, chase, ping-pong; on the beat, the bars or a stem's hits, where the camera is on. Keyed per
            frame (Constant), the brightness one knob (a simple driver per light).
  Blur      motion blur for the shots' whips (the user's favourite smear), on while section cameras are used and
            put back as it was when they are all removed.
  Fit       Fit Shots to the Look (on for new scenes; scenes that had section cameras before keep their framing
            until you switch it on): every Look has a band of camera heights it reads best from (layers.CAM_BAND:
            waves and bars that stand up go flat from straight above, rings on the floor go flat from the ground),
            and each shot's camera is turned up or down round the subject into that band, softly, its move
            otherwise the same (a Look of your own: at least 20 degrees up when it is flat, else as reviewed); a
            camera turned down from high above comes in no further out than the Look's own orbit camera (inside
            the set: a top-down shot from 30 m up would otherwise look at the set's walls), widening its lens to
            keep the framing; and the camera stays under the set's lowest thing over the subject (lamp heads, a
            lighting rig), sliding along its view and widening its lens the same way.
  Laps      a shot put on a camera by hand starts at 1 bar a lap; the Studio halves or doubles it (×2, ½) or drags
            the lap longer or shorter in half bars (Auto: the speed it was made at).
  Drum Cam  a camera can cut to a new shot on the drums' strong moments instead (shots/drumcam.py): Kick Cuts, Snare
            Snaps, Fills & Crashes, Busier = Faster, at most one cut every Change Every (1 bar ... the whole song),
            which can be keyframed along the song.
  Feel      with the song's Feel-based timing on (songfeel.py), Auto laps go at the felt speed of the section a camera
            starts in (its feel x its intensity: half time, half as fast) and Auto Shots picks shots by intensity as
            well as label.
"""
import json
import math
import time

import bpy
import numpy as np
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       IntProperty, PointerProperty, StringProperty)
from mathutils import Matrix, Vector

from . import bake, transport
from . import bpmcams as BC
from .bpmcams import eduard as EDU
from .shots import AUTO, beatlights as BL, drumcam as DC, retime as RT, sampler
from .shots import shot as shot_info

CAM = 'CAM_MX_Shot'
CAM_FLAT = 'CAM_MX_ShotFlat'
CAM_FISH = 'CAM_MX_ShotFisheye'      # the BPM Cameras' fisheye shots (MF): a panoramic fisheye, rendered in Cycles
LIGHTS = 'MX_BeatLights'
FLOOR_Z = -1.6
MARK = 'mx_shot_markers'
SAVED = 'mx_shot_saved'
MB_SAVED = 'mx_shot_mb'
BARS_ITEMS = [('AUTO', 'Auto', 'As many bars as keep the shot nearest the speed it was made at'),
              ('0.5', '½ Bar', 'One lap every half bar'), ('1', '1 Bar', 'One lap every bar'),
              ('2', '2 Bars', 'One lap every 2 bars'), ('4', '4 Bars', 'One lap every 4 bars'),
              ('8', '8 Bars', 'One lap every 8 bars'), ('16', '16 Bars', 'One lap every 16 bars'),
              ('32', '32 Bars', 'One lap every 32 bars')]
FRONT_ITEMS = [('AUTO', 'Auto', 'Visualizers: the side Mixxer\'s orbit camera looks from. An object: its -Y side '
                                '(the front in Blender\'s Front view)'),
               ('NY', '-Y', 'The subject faces -Y'), ('PY', '+Y', 'The subject faces +Y'),
               ('PX', '+X', 'The subject faces +X'), ('NX', '-X', 'The subject faces -X')]
FRONT_DEG = {'PX': 0.0, 'PY': 90.0, 'NX': 180.0, 'NY': -90.0}
EVERY_PATH = 'mixxer_shots.drum_every'
EVERY_ITEMS = [(k, lab, desc, n) for k, lab, desc, n in DC.EVERY]
FOLLOW_ITEMS = [('NONE', 'Off', 'Light Power stays where you set it'),
                ('drums', 'Drums', 'Brighter as the drums play harder'), ('kick', 'Kick', 'Pumps with the kick'),
                ('snare', 'Snare', 'Pumps with the snare'), ('hats', 'Hi-hats', 'Flickers with the hi-hats'),
                ('bass', 'Bass', 'Brighter as the bass plays harder'),
                ('vocals', 'Vocals', 'Brighter while the vocals sing'), ('other', 'Other', 'With the other stem'),
                ('guitar', 'Guitar', 'With the guitar'), ('keys', 'Keys', 'With the keys / piano'),
                ('toms', 'Toms', 'With the toms (Split Drums)'), ('cymbals', 'Cymbals', 'With the cymbals (Split Drums)'),
                ('mix', 'Mix', 'With the whole song\'s level'), ('energy', 'Energy', 'With the song\'s energy')]
LANE_H = {'COMPACT': 0.6, 'FILM': 1.0, 'LARGE': 1.6}     # camera tracks' height x the tracks' height
FIT_LIFT = 20.0          # degrees: the least a flat Look of your own is looked down at (Fit Shots to the Look)
FIT_SOFT = 3.0           # degrees: how softly the band's edges ease in (a camera well inside it is unchanged)
HEAD_GAP = 0.4           # metres: the camera stays this far under the set's lowest thing over the subject
_GUARD = {'on': False}
STATUS = {'text': '', 't': 0.0}
_EVERY_SIG = {}


# ====================================================================================== settings
def _upd(self, context):
    if _GUARD['on']:
        return
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    lap = getattr(self, 'lap', None)
    if lap is not None and abs(lap * 2.0 - round(lap * 2.0)) > 1e-6:       # laps in half bars
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            self.lap = max(0.5, round(lap * 2.0) / 2.0)
        finally:
            _GUARD['on'] = _g0
    try:
        apply(sc)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer section cameras:', e)
    _redraw()


def _upd_subject(self, context):
    if _GUARD['on']:
        return
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    fit_subject(sc)
    _upd(self, context)


def _upd_every(self, context):
    """Change Every set by hand: with keyframes it is keyed on the bar line under the playhead (it changes from
    there on), else the whole song takes it."""
    if _GUARD['on']:
        return
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    fc = scene_fcurve(sc, EVERY_PATH)
    if fc is not None and len(fc.keyframe_points):
        key_every(sc, self.drum_every, bar_frame(sc))
        return
    _upd(self, context)


def _upd_follow(self, context):
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    _power(sc)
    for o in _light_objects():
        try:
            _driver(o, sc)
        except Exception as e:
            print('Mixxer beat lights follow:', e)
    _redraw()


def _poll_subject(self, ob):
    return ob.type in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'EMPTY', 'CURVES', 'POINTCLOUD', 'VOLUME')


TRIGGER_ITEMS = [(k, lab, desc) for k, lab, desc, _kind, _ch in BL.TRIGGERS]


class MixxerShotSection(bpy.types.PropertyGroup):
    """A section's camera as files before free camera blocks kept it (read once into blocks: _migrate_blocks)."""
    start: FloatProperty(name='Start', description='Where the section starts (s)')
    label: StringProperty(name='Section')
    shot: StringProperty(name='Shot', default='', update=_upd,
                         description='The Machine Shot for this section (empty: Mixxer\'s own camera)')
    bars: EnumProperty(name='Bars per Lap (old)', items=BARS_ITEMS, default='AUTO', options={'HIDDEN'},
                       description='Files from before draggable laps: read once into Auto / Bars per Lap')
    lap_auto: BoolProperty(name='Auto', default=True, update=_upd,
                           description='Bars per lap: as many as keep the shot nearest the speed it was made at')
    lap: FloatProperty(name='Bars per Lap', default=1.0, min=0.5, max=64.0, soft_max=16.0, step=50, precision=1,
                       update=_upd, description='How many bars one lap of the shot takes, in half bars (drag the '
                                                'block\'s loop handle in the Studio\'s Camera track)')
    offset: IntProperty(name='Bar Offset', default=0, min=-32, max=32, update=_upd,
                        description='Start the laps this many bars later')
    mirror: BoolProperty(name='Mirror', default=False, update=_upd,
                         description='The same move the other way round (left and right swapped)')
    lights: EnumProperty(name='Beat Lights', items=BL.PATTERNS, default='OFF', update=_upd,
                         description='Hidden lights above the subject, flashing on the beat or a stem\'s hits')
    trigger: EnumProperty(name='Trigger', items=TRIGGER_ITEMS, default='BEAT', update=_upd,
                          description='What makes the lights flash')
    color: FloatVectorProperty(name='Light Colour', subtype='COLOR', size=3, min=0.0, max=1.0, default=BL.WHITE,
                               update=_upd, description='The beat lights\' colour in this section (white: the '
                                                        'Machine Shot look)')
    power: FloatProperty(name='Light Power', default=1.0, min=0.0, max=8.0, soft_max=3.0, update=_upd,
                         description='How bright this section\'s beat lights are (1 = the round-16 levels)')
    drum: BoolProperty(name='Drum Cam', default=False, update=_upd,
                       description='Cut to a new shot on the drums\' strong moments in this section (Drum Cam)')
    drum_preset: EnumProperty(name='Drum Cam', items=DC.PRESETS, default='KICK', update=_upd,
                              description='Which drum moments cut to a new shot')


def _redraw_only(self, context):
    _redraw()


def _poll_camera(self, ob):
    return ob.type == 'CAMERA'


class MixxerCamLine(bpy.types.PropertyGroup):
    """A camera line in the Studio (like a video track): the cameras on it never overlap each other; where cameras on
    different lines overlap, the one that started last is on. Its cameras wear its colour (like Logic's regions)."""
    uid: IntProperty(options={'HIDDEN'})
    name: StringProperty(name='Name', default='Camera', update=_redraw_only)
    group: IntProperty(default=0, options={'HIDDEN'}, description='The group it is in (0: none)')
    mute: BoolProperty(name='Mute', default=False, update=_upd,
                       description='Leave this line\'s cameras out (the cameras under them, or the orbit camera, '
                                   'show there)')
    color_id: IntProperty(default=-1, min=-1, options={'HIDDEN'}, update=_redraw_only,
                          description='Its colour (one of LINE_COLORS; -1: by its place, a line from before colours)')


class MixxerCamGroup(bpy.types.PropertyGroup):
    """A group of camera lines (a folder in the Studio's track list): open or closed, muted together."""
    uid: IntProperty(options={'HIDDEN'})
    name: StringProperty(name='Name', default='Group', update=_redraw_only)
    open: BoolProperty(name='Open', default=True, update=_redraw_only,
                       description='Show the group\'s lines (closed: one row with what its cameras show)')
    mute: BoolProperty(name='Mute', default=False, update=_upd, description='Leave the group\'s cameras out')
    kind: StringProperty(default='', options={'HIDDEN'},
                         description='AUTO: made by Auto Shots, DRUM: by Drum Cam for Every Section (they replace '
                                     'their own group when used again)')


class MixxerShotBlock(bpy.types.PropertyGroup):
    """A camera on the Studio's Camera track: a Machine Shot (or Drum Cam, or Mixxer's own camera with beat lights)
    from bar line b0 to bar line b1, free of the arrangement (moving or splitting a section doesn't move it). Where
    there is no block the song has Mixxer's orbit camera."""
    uid: IntProperty(options={'HIDDEN'})
    b0: FloatProperty(name='Start', options={'HIDDEN'},
                      description='Where the camera starts, in bars (0 = bar 1; a pickup before bar 1 is negative)')
    b1: FloatProperty(name='End', options={'HIDDEN'},
                      description='Where it ends, in bars (the bar line after its last bar)')
    shot: StringProperty(name='Shot', default='', update=_upd,
                         description='The Machine Shot (empty: Mixxer\'s own camera)')
    lap_auto: BoolProperty(name='Auto', default=True, update=_upd,
                           description='Bars per lap: as many as keep the shot nearest the speed it was made at')
    lap: FloatProperty(name='Bars per Lap', default=1.0, min=0.5, max=64.0, soft_max=16.0, step=50, precision=1,
                       update=_upd, description='How many bars one lap of the shot takes, in half bars (×2 / ½ on the '
                                                'block, or drag its loop handle in the Studio\'s Camera track)')
    offset: IntProperty(name='Bar Offset', default=0, min=-32, max=32, update=_upd,
                        description='Start the laps this many bars later')
    mirror: BoolProperty(name='Mirror', default=False, update=_upd,
                         description='The same move the other way round (left and right swapped)')
    lights: EnumProperty(name='Beat Lights', items=BL.PATTERNS, default='OFF', update=_upd,
                         description='Hidden lights above the subject, flashing on the beat or a stem\'s hits')
    trigger: EnumProperty(name='Trigger', items=TRIGGER_ITEMS, default='BEAT', update=_upd,
                          description='What makes the lights flash')
    color: FloatVectorProperty(name='Light Colour', subtype='COLOR', size=3, min=0.0, max=1.0, default=BL.WHITE,
                               update=_upd, description='The beat lights\' colour under this camera (white: the '
                                                        'Machine Shot look)')
    power: FloatProperty(name='Light Power', default=1.0, min=0.0, max=8.0, soft_max=3.0, update=_upd,
                         description='How bright the beat lights under this camera are (1 = the round-16 levels)')
    drum: BoolProperty(name='Drum Cam', default=False, update=_upd,
                       description='Cut to a new shot on the drums\' strong moments (Drum Cam)')
    drum_preset: EnumProperty(name='Drum Cam', items=DC.PRESETS, default='KICK', update=_upd,
                              description='Which drum moments cut to a new shot')
    line: IntProperty(default=0, options={'HIDDEN'}, description='The camera line it is on (its uid)')
    beat_lock: BoolProperty(name='On the Beat', default=False, update=_upd,
                            description='A music shot counted in the song\'s beats: its cuts, snaps and whips land '
                                        'on beats in any bar (3/4, 5/4, 7/8 too), at the felt tempo\'s octave')
    empty: BoolProperty(name='Empty Camera', default=False, options={'HIDDEN'},
                        description='A plain camera of its own with no keys or moves: place it yourself')
    cam: PointerProperty(type=bpy.types.Object, name='Camera', poll=_poll_camera, update=_upd,
                         description='The Empty Camera\'s camera object')
    bpmcam: StringProperty(name='BPM Camera', default='', update=_upd,
                           description='A BPM Camera (the Music Catalogue\'s code): built from the song\'s own beats '
                                       'for these bars, every change in motion on a beat (empty: a Machine Shot)')
    energy: FloatProperty(name='Energy', default=1.0, min=0.0, max=1.5, step=10, precision=2, update=_upd,
                          description='How busy the BPM Camera is, not how fast the song is: 0.5 half as many hits '
                                      'with longer moves, 1 as reviewed, 1.5 up to twice as many (never more than one '
                                      'a beat)')


class MixxerShots(bpy.types.PropertyGroup):
    sections: CollectionProperty(type=MixxerShotSection)          # (files from before camera blocks)
    blocks: CollectionProperty(type=MixxerShotBlock)
    uid_next: IntProperty(default=1, options={'HIDDEN'})
    lines: CollectionProperty(type=MixxerCamLine)
    groups: CollectionProperty(type=MixxerCamGroup)
    line_next: IntProperty(default=1, options={'HIDDEN'})
    group_next: IntProperty(default=1, options={'HIDDEN'})
    lines_v: IntProperty(default=0, options={'HIDDEN'},
                         description='1: the cameras are on camera lines (an older file\'s were put on one line)')
    cams_open: BoolProperty(name='Camera Lines', default=True, update=_redraw_only,
                            description='Show the camera lines under the Cameras track')
    auto_prefer_favs: BoolProperty(name='Prefer My Favourites', default=True,
                                   description='Auto Shots: your starred music shots first, by pace (calm stretches '
                                               'the 60 BPM ones, medium the 120, fast the 240); where none of yours '
                                               'fits, other music shots of that pace. Every Auto Shot is on the beat')
    auto_only_favs: BoolProperty(name='Only Use Favourites', default=False,
                                 description='Auto Shots: nothing but your starred shots (the nearest pace when none '
                                             'fits)')
    new_bars: EnumProperty(name='New Cameras', default='1', update=lambda s, c: _redraw(), items=[
        ('1', '1 Bar', 'A new camera is one bar long'),
        ('2', '2 Bars', 'A new camera is two bars long'),
        ('4', '4 Bars', 'A new camera is four bars long'),
        ('8', '8 Bars', 'A new camera is eight bars long')],
        description='How long a new camera is: a shot dragged in from the Shots view, the + buttons, a '
                    'double-click (drag a camera\'s end for more or less)')
    auto_kind: EnumProperty(name='Auto Shots Use', default='MACHINE', items=[
        ('MACHINE', 'Machine', 'Auto Shots: the Machine Shots (as before)'),
        ('BPM', 'BPM', 'Auto Shots: BPM Cameras, built from the song\'s beats, by pace (the fisheye ones only while '
                       'the song renders in Cycles)'),
        ('BOTH', 'Both', 'Auto Shots: Machine Shots and BPM Cameras in turn'),
        ('EDUARD', 'Eduard', 'Auto Shots: Eduard_ov\'s cut timing and camera moves (the /eduard skill): a shot every '
                             '6 to 8 beats, builds cutting 4-2-1-1 into the drop, a punch on the drop, low wide '
                             'pushes, whips and skims, his shake on the kicks; every cut on a beat')],
        description='Which cameras Auto Shots uses')
    auto_every: EnumProperty(name='New Camera Every', default='8', items=[
        ('4', 'Every 4 Bars', 'Auto Shots: a new camera every 4 bars (and where the tempo changes)'),
        ('8', 'Every 8 Bars', 'Auto Shots: a new camera every 8 bars (and where the tempo changes)'),
        ('16', 'Every 16 Bars', 'Auto Shots: a new camera every 16 bars (and where the tempo changes)'),
        ('0', 'Every Section', 'Auto Shots: one camera per section (and where the tempo changes)')])
    blocks_v: IntProperty(default=0, options={'HIDDEN'},
                          description='1: the cameras are blocks (an older file\'s section rows were read into them)')
    active: IntProperty(name='Section', default=0, min=0)
    subject: EnumProperty(name='Subject', default='VIZ', update=_upd_subject, items=[
        ('VIZ', 'Visualizers', 'Frame the shots on the visualizers'),
        ('OBJECT', 'Object', 'Frame the shots on a model or logo of your own')])
    subject_obj: PointerProperty(type=bpy.types.Object, name='Object', poll=_poll_subject, update=_upd_subject,
                                 description='The model or logo the shots are framed on (its whole hierarchy)')
    front: EnumProperty(name='Front', items=FRONT_ITEMS, default='AUTO', update=_upd_subject)
    distance: FloatProperty(name='Distance', default=1.0, min=0.3, max=4.0, soft_min=0.5, soft_max=2.0, update=_upd,
                            description='The camera this many times further from the subject than the shot frames it '
                                        '(1 = as reviewed)')
    motion_blur: BoolProperty(name='Motion Blur', default=True, update=_upd,
                              description='Render with motion blur while section cameras are used, for the heavy '
                                          'smear on fast whips (put back as it was when they are all removed)')
    lights_power: FloatProperty(name='Beat Light Power', default=1.0, min=0.0, max=10.0, soft_max=4.0,
                                update=lambda s, c: _power(s.id_data),
                                description='All beat lights at once (live, no re-keying)')
    hats: BoolProperty(name='Hi-hat ticks', default=True, update=_upd,
                       description='Kick & Snare: the hi-hats tick all the panels on low')
    lights_follow: EnumProperty(name='Follow', items=FOLLOW_ITEMS, default='NONE', update=_upd_follow,
                                description='Light Power follows a stem or channel: brighter as it plays harder')
    lights_follow_amount: FloatProperty(name='Follow', default=0.75, min=0.0, max=1.0, subtype='FACTOR',
                                        update=lambda s, c: _power(s.id_data),
                                        description='How much the lights follow it (0: not at all, 1: dark when it '
                                                    'is silent)')
    drum_every: EnumProperty(name='Change Every', items=EVERY_ITEMS, default='4', update=_upd_every,
                             description='Drum Cam: at most one cut every this long. Keyframe it to change it along '
                                         'the song (from 1 bar in a drop to the whole song in a break)')
    drum_fit: BoolProperty(name='Whole Move per Cut', default=False, update=_upd,
                           description='Drum Cam: every cut plays its shot\'s whole move (sped up or slowed down to '
                                       'the cut); off: the shots run at their own speed and a cut can come mid-move')
    lane_size: EnumProperty(name='Camera Tracks', default='FILM', update=lambda s, c: _redraw(), items=[
        ('COMPACT', 'Compact', 'Thin camera tracks'),
        ('FILM', 'Filmstrip', 'What the camera sees, bar by bar (Solid mode)'),
        ('LARGE', 'Large Filmstrip', 'Bigger frames')])
    fit_look: BoolProperty(name='Fit Shots to the Look', default=True, update=_upd,
                           description='Flat Looks are seen from above (every shot looks down at them, never '
                                       'edge-on) and the camera stays under the set\'s ceiling lamps, widening its '
                                       'lens to keep the framing. Off: the shots exactly as reviewed')
    fly_inside: BoolProperty(name='Fly-Through Inside', default=True, update=_upd,
                             description='In a fly-through Look (the tunnels, the tile flight, the isoline land: '
                                         'Mixxer\'s camera inside it, looking down it) every camera stays inside on '
                                         'its axis: a shot\'s turn round the subject becomes a roll round the tunnel, '
                                         'its height a look down, its lens and distance the lens - its cuts and moves '
                                         'still land where they did on the music. Off: the shots round the Look\'s '
                                         'box')
    box_base: FloatVectorProperty(size=3, options={'HIDDEN'})
    box_size: FloatVectorProperty(size=3, options={'HIDDEN'})
    box_heading: FloatProperty(options={'HIDDEN'})
    box_reach: FloatProperty(default=0.0, options={'HIDDEN'},
                             description='How far from the subject\'s centre the Look\'s own orbit camera is (m): '
                                         'the furthest a shot turned down from above comes in from')
    box_head: FloatProperty(default=-1.0, options={'HIDDEN'},
                            description='The lowest thing of the set over the subject (world z; 0: nothing over it; '
                                        '-1: not measured yet)')


def _power(sc):
    st = getattr(sc, 'mixxer_shots', None)
    v = float(st.lights_power) if st is not None else 1.0
    sc['mx_beat_lights_power'] = v
    sc['mx_beat_lights_follow'] = float(st.lights_follow_amount) if st is not None and \
        st.lights_follow != 'NONE' else 0.0
    for o in _light_objects():
        try:
            o.data.update_tag()
        except Exception:
            pass
    _redraw()


def _redraw():
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type in ('VIEW_3D', 'PROPERTIES', 'SEQUENCE_EDITOR', 'DOPESHEET_EDITOR', 'NODE_EDITOR'):
                    a.tag_redraw()
    except Exception:
        pass


# ====================================================================================== cameras on lines
def song_sections(scene):
    return [s for s in (bake.song_cached(scene) or {}).get('sections', []) if s.get('end', 0) > s.get('start', 0)]


FIELDS = ('shot', 'lap', 'lap_auto', 'offset', 'mirror', 'lights', 'trigger', 'color', 'power', 'drum', 'drum_preset',
          'empty', 'beat_lock', 'bpmcam', 'energy')
MIN_BLOCK = 0.25         # bars: a camera trimmed shorter than this (a beat in 4/4) goes
EPS = 1e-4
EMPTY_TAG = 'mixxer_empty_cam'


def _migrate(st):
    """Rows saved before draggable laps: their Bars per Lap menu becomes Auto or a lap length."""
    for it in st.sections:
        if 'bars' not in it.keys():
            continue
        v = it.bars
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            if v == 'AUTO':
                it.lap_auto = True
            else:
                it.lap_auto = False
                it.lap = float(v)
            it.property_unset('bars')
        except Exception as e:
            print('Mixxer section cameras: old Bars per Lap:', e)
        finally:
            _GUARD['on'] = _g0


def fields_of(it, refs=False):
    """A camera's settings (refs: its Empty Camera object too, for the pieces of a camera cut in two)."""
    d = {k: getattr(it, k) for k in FIELDS if hasattr(it, k)}
    d['color'] = tuple(d['color'])
    if refs and getattr(it, 'cam', None) is not None:
        d['cam'] = it.cam
    return d


def _set_fields(it, d):
    for k in FIELDS + ('cam',):
        if k in d:
            try:
                setattr(it, k, tuple(d[k]) if k == 'color' else d[k])
            except Exception:
                pass


def _migrate_blocks(scene):
    """Files from before camera blocks: each section's camera (its shot, Drum Cam or beat lights) becomes a camera on
    the section's bars, so the song looks exactly as it did; from then on the cameras don't follow the sections."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None or st.blocks_v >= 1:
        return False
    rows = [it for it in st.sections if it.shot or it.drum or it.lights != 'OFF']
    secs = song_sections(scene)
    if rows and (not scene.get('mixxer_song') or not secs):
        return False                                     # (placed once the song's sections are there)
    G = grid(scene) if rows else None
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        line = 0
        for k, it in enumerate(st.sections):
            if not (it.shot or it.drum or it.lights != 'OFF'):
                continue
            s = next((x for x in secs if abs(float(x['start']) - float(it.start)) < 0.05), None)
            if s is None and k < len(secs):
                s = secs[k]
            if s is None:
                continue
            if not line:
                line = _new_line(st, at=len(st.lines))
            _new(st, float(G.bars(s['start'])), float(G.bars(s['end'])), fields_of(it), line)
        _sort(st)
        st.blocks_v = 1
        st.lines_v = max(1, st.lines_v)
    finally:
        _GUARD['on'] = _g0
    return True


def _migrate_lines(st):
    """Files from before camera lines: their cameras (which never overlapped) go on one line, so the song looks
    exactly as it did; any camera whose line has gone gets a line of its own."""
    changed = False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if st.lines_v < 1:
            if len(st.blocks):
                lu = _new_line(st, at=len(st.lines))
                for it in st.blocks:
                    if not it.line:
                        it.line = lu
            st.lines_v = 1
            changed = True
        have = {ln.uid for ln in st.lines}
        for it in st.blocks:
            if it.line not in have:
                it.line = _new_line(st, at=0)
                have.add(it.line)
                changed = True
    finally:
        _GUARD['on'] = _g0
    return changed


def sync(scene):
    """The cameras are blocks of their own on camera lines (they don't follow the arrangement); an older file's
    section rows are read into blocks once, and blocks from before camera lines go on one line."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return False
    _migrate(st)
    a = _migrate_blocks(scene)
    b = _migrate_lines(st)
    if any(ln.color_id < 0 for ln in st.lines):
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            _freeze_colors(st)
        finally:
            _GUARD['on'] = _g0
    return a or b


def in_sync(scene):
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return True
    if st.lines_v < 1 and len(st.blocks):
        return False
    return st.blocks_v >= 1 or not any(it.shot or it.drum or it.lights != 'OFF' for it in st.sections)


def song_bars(scene):
    """(first, last) bar position of the song: its first and its last moment (a pickup before bar 1 is negative)."""
    info = bake.song_cached(scene) or {}
    fps = transport.fps(scene)
    dur = float(info.get('duration') or 0.0) or max(0.0, (scene.frame_end + 1 - transport.start_frame(scene)) / fps)
    G = grid(scene)
    return float(G.bars(0.0)), float(G.bars(dur))


def bar_time(scene, b):
    """Seconds of a bar position (the song's grid, tempo maps included)."""
    return float(grid(scene).time_at_bar(float(b)))


def time_bar(scene, t):
    return float(grid(scene).bars(float(t)))


def blocks(scene):
    st = getattr(scene, 'mixxer_shots', None)
    return list(st.blocks) if st is not None else []


def by_uid(scene, uid):
    """(index, camera block) of a uid, or (-1, None)."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is not None:
        for i, it in enumerate(st.blocks):
            if it.uid == uid:
                return i, it
    return -1, None


def item(scene, index):
    """The index-th camera block (in song order), or None."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return None
    return st.blocks[index] if 0 <= index < len(st.blocks) else None


# ------------------------------------------------------------------------------------ selection
def _ids(raw):
    out = []
    for x in str(raw or '').split(','):
        x = x.strip()
        if x.lstrip('-').isdigit():
            out.append(int(x))
    return out


def selected(scene):
    """(index, block) of the camera selected last (the Inspector shows it), or (-1, None)."""
    return by_uid(scene, int(scene.get('mx_sel_shot', -1)))


def selection(scene):
    """The uids of the selected cameras (in the order they were picked; the last is the one the Inspector shows)."""
    have = {it.uid for it in blocks(scene)}
    sel = [u for u in _ids(scene.get('mx_sel_shots', '')) if u in have]
    a = int(scene.get('mx_sel_shot', -1))
    if a in have and a not in sel:
        sel.append(a)
    return sel


def set_selection(scene, uids, active=None, lines=True):
    """Select these cameras (active: the one the Inspector shows; lines: their lines are selected too)."""
    uids = [int(u) for u in dict.fromkeys(uids)]
    scene['mx_sel_shots'] = ','.join(str(u) for u in uids)
    a = int(active) if active is not None else (uids[-1] if uids else -1)
    scene['mx_sel_shot'] = a
    if lines:
        its = [by_uid(scene, u)[1] for u in uids]
        ls = [it.line for it in its if it is not None]
        if ls:
            set_line_selection(scene, ls)


def select(scene, uid):
    """This camera alone is selected (and its line)."""
    set_selection(scene, [int(uid)] if int(uid) >= 0 else [], int(uid))


def line_selection(scene):
    have = {ln.uid for ln in lines(scene)}
    return [u for u in _ids(scene.get('mx_sel_lines', '')) if u in have]


def set_line_selection(scene, luids):
    scene['mx_sel_lines'] = ','.join(str(int(u)) for u in dict.fromkeys(luids))


# ------------------------------------------------------------------------------------ lines and groups
def lines(scene):
    st = getattr(scene, 'mixxer_shots', None)
    return list(st.lines) if st is not None else []


def line_by_uid(scene, luid):
    """(index, line) of a line's uid (its place top to bottom), or (-1, None)."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is not None:
        for i, ln in enumerate(st.lines):
            if ln.uid == luid:
                return i, ln
    return -1, None


def group_by_uid(scene, guid):
    st = getattr(scene, 'mixxer_shots', None)
    if st is not None and guid:
        for i, g in enumerate(st.groups):
            if g.uid == guid:
                return i, g
    return -1, None


def line_blocks(scene, luid):
    """The cameras on a line, in song order."""
    return [it for it in blocks(scene) if it.line == luid]


def group_lines(scene, guid):
    return [ln for ln in lines(scene) if ln.group == guid]


def line_muted(scene, ln):
    """A line left out: muted itself, or its group is."""
    if ln is None:
        return True
    if ln.mute:
        return True
    g = group_by_uid(scene, ln.group)[1]
    return bool(g is not None and g.mute)


def _next_name(names, stem):
    n = 0
    for nm in names:
        m = nm[len(stem):].strip() if nm.startswith(stem) else ''
        if m.isdigit():
            n = max(n, int(m))
    return '%s %d' % (stem, n + 1)


# the camera lines' colours (their cameras wear them, like Logic's regions): a new line gets one of its own
LINE_COLORS = [(0.38, 0.66, 0.92), (0.40, 0.78, 0.64), (0.92, 0.66, 0.34), (0.82, 0.48, 0.76), (0.62, 0.74, 0.36),
               (0.90, 0.46, 0.42), (0.52, 0.56, 0.95), (0.86, 0.80, 0.40)]


def color_id(ln, i):
    """A line's colour (index into LINE_COLORS); a line from before line colours: by its place i, as it showed."""
    c = int(getattr(ln, 'color_id', -1))
    return (c if c >= 0 else int(i)) % len(LINE_COLORS)


def line_rgb(scene, luid):
    """The colour of a camera line (and of its cameras)."""
    i, ln = line_by_uid(scene, luid)
    return LINE_COLORS[color_id(ln, i)] if ln is not None else LINE_COLORS[0]


def _freeze_colors(st):
    """Lines from before line colours keep the colour they showed (by their place) for good, so adding, removing or
    moving a line never changes another line's colour."""
    for i, ln in enumerate(st.lines):
        if ln.color_id < 0:
            ln.color_id = i % len(LINE_COLORS)


def pick_color(st, at):
    """The colour for a new line going in at index `at` (counted among the lines there now): never the colour of the
    lines just above and below it, the one used least (the next after the line above's when several are), so new
    lines come in blue, green, orange, pink ..."""
    n = len(LINE_COLORS)
    ids = [color_id(ln, i) for i, ln in enumerate(st.lines)]
    at = max(0, min(int(at), len(ids)))
    above = ids[at - 1] if at > 0 else None
    below = ids[at] if at < len(ids) else None
    start = ((above + 1) if above is not None else (below + 1) if below is not None else 0) % n
    use = [ids.count(k) for k in range(n)]
    cand = [k for k in range(n) if k != above and k != below] or list(range(n))
    return min(cand, key=lambda k: (use[k], (k - start) % n))


def _recolor_clash(st, luid):
    """A new line that ended up next to a line of its own colour (its group gathered it elsewhere) takes another."""
    idx = next((i for i, ln in enumerate(st.lines) if ln.uid == luid), None)
    if idx is None:
        return
    me = st.lines[idx]
    near = [color_id(st.lines[j], j) for j in (idx - 1, idx + 1) if 0 <= j < len(st.lines)]
    if me.color_id in near:
        rest = [ln for j, ln in enumerate(st.lines) if j != idx]
        n = len(LINE_COLORS)
        use = [sum(1 for j, ln in enumerate(rest) if color_id(ln, j) == k) for k in range(n)]
        cand = [k for k in range(n) if k not in near] or list(range(n))
        me.color_id = min(cand, key=lambda k: (use[k], (k - me.color_id) % n))


def _new_line(st, name=None, group=0, at=0):
    """A new camera line at index `at` (0: the top), in a colour of its own. -> its uid (never keep a line across
    this: the list moves)."""
    _freeze_colors(st)
    col = pick_color(st, at)
    ln = st.lines.add()
    ln.uid = max(1, st.line_next)
    st.line_next = ln.uid + 1
    uid = ln.uid
    ln.name = name or _next_name([x.name for x in st.lines], 'Camera')
    ln.group = int(group)
    ln.color_id = col
    at = max(0, min(int(at), len(st.lines) - 1))
    if at != len(st.lines) - 1:
        st.lines.move(len(st.lines) - 1, at)
    return uid


def new_line(scene, name=None, group=0, at=0):
    st = scene.mixxer_shots
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        uid = _new_line(st, name, group, at)
        _normalize(st)
        _recolor_clash(st, uid)
    finally:
        _GUARD['on'] = _g0
    return uid


def _new_group(st, name=None, kind='', open_=True):
    g = st.groups.add()
    g.uid = max(1, st.group_next)
    st.group_next = g.uid + 1
    g.name = name or _next_name([x.name for x in st.groups], 'Group')
    g.kind = kind
    g.open = open_
    return g.uid


def _normalize(st):
    """Every group's lines together (where its first line is), lines in no group or a group that has gone loose,
    empty groups gone."""
    gids = {g.uid for g in st.groups}
    for ln in st.lines:
        if ln.group and ln.group not in gids:
            ln.group = 0
    lst = [(ln.uid, ln.group) for ln in st.lines]
    order, seen = [], set()
    for u, g in lst:
        if not g:
            order.append(u)
        elif g not in seen:
            seen.add(g)
            order += [u2 for u2, g2 in lst if g2 == g]
    for target, u in enumerate(order):
        cur = next(i for i, ln in enumerate(st.lines) if ln.uid == u)
        if cur != target:
            st.lines.move(cur, target)
    used_g = {ln.group for ln in st.lines if ln.group}
    for i in reversed(range(len(st.groups))):
        if st.groups[i].uid not in used_g:
            st.groups.remove(i)


def _prune_lines(scene, luids):
    """Lines left with no camera by an edit go (and a group left with no line)."""
    st = scene.mixxer_shots
    on = {it.line for it in st.blocks}
    gone = False
    _freeze_colors(st)                  # (the lines under a line that goes keep their colours)
    for i in reversed(range(len(st.lines))):
        u = st.lines[i].uid
        if u in luids and u not in on:
            st.lines.remove(i)
            gone = True
    if gone:
        _normalize(st)
    return gone


def group_of_lines(scene, luids, name=None):
    """Put these lines in a new group (in their order, where the first of them is). -> its uid, or 0."""
    st = scene.mixxer_shots
    want = set(int(u) for u in luids)
    if not any(ln.uid in want for ln in st.lines):
        return 0
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        gid = _new_group(st, name)
        for ln in st.lines:
            if ln.uid in want:
                ln.group = gid
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return gid


def ungroup(scene, guid):
    """The group goes; its lines stay where they are."""
    st = scene.mixxer_shots
    i, g = group_by_uid(scene, guid)
    if g is None:
        return False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for ln in st.lines:
            if ln.group == guid:
                ln.group = 0
        st.groups.remove(i)
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return True


def set_line_group(scene, luid, guid):
    """Move a line into a group (at its end; 0: out of its group, just under it)."""
    st = scene.mixxer_shots
    i, ln = line_by_uid(scene, luid)
    if ln is None:
        return False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        old = ln.group
        if guid:
            idx = [k for k, x in enumerate(st.lines) if x.group == guid]
            ln.group = guid
            if idx:
                to = max(idx) if max(idx) > i else max(idx) + 1
                st.lines.move(i, min(to, len(st.lines) - 1))
        else:
            ln.group = 0
            idx = [k for k, x in enumerate(st.lines) if x.group == old and x.uid != luid]
            if idx and old:
                to = max(idx)
                if to >= i:
                    st.lines.move(i, to)
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return True


def move_line(scene, luid, to, guid=None):
    """Move a line to index `to` (in the list as it is without it), into group guid (None: as the place says: inside
    a group's lines it joins that group, else none)."""
    st = scene.mixxer_shots
    i, ln = line_by_uid(scene, luid)
    if ln is None:
        return False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        others = [x for x in st.lines if x.uid != luid]
        to = max(0, min(int(to), len(others)))
        if guid is None:
            above = others[to - 1].group if to > 0 else 0
            below = others[to].group if to < len(others) else 0
            guid = above if above and above == below else ln.group if ln.group in (above, below) and ln.group else 0
        ln.group = int(guid)
        st.lines.move(i, to)
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return True


def move_group(scene, guid, to):
    """Move a whole group to line index `to` (in the list as it is without its lines)."""
    st = scene.mixxer_shots
    mine = [ln.uid for ln in st.lines if ln.group == guid]
    if not mine:
        return False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        others = [ln.uid for ln in st.lines if ln.group != guid]
        to = max(0, min(int(to), len(others)))
        while to < len(others) and to > 0:        # not inside another group: past its end
            a = line_by_uid(scene, others[to - 1])[1]
            b = line_by_uid(scene, others[to])[1]
            if a.group and a.group == b.group:
                to += 1
            else:
                break
        order = others[:to] + mine + others[to:]
        for target, u in enumerate(order):
            cur = next(k for k, ln in enumerate(st.lines) if ln.uid == u)
            if cur != target:
                st.lines.move(cur, target)
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return True


def delete_line(scene, luid):
    """A line and its cameras go (their Empty Cameras too)."""
    st = scene.mixxer_shots
    i, ln = line_by_uid(scene, luid)
    if ln is None:
        return False
    for uid in [it.uid for it in st.blocks if it.line == luid]:
        remove_block(scene, uid, prune=False)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        i, ln = line_by_uid(scene, luid)
        if ln is not None:
            st.lines.remove(i)
        _normalize(st)
    finally:
        _GUARD['on'] = _g0
    return True


def delete_group(scene, guid):
    for ln in group_lines(scene, guid):
        delete_line(scene, ln.uid)
    i, g = group_by_uid(scene, guid)
    if g is not None:
        scene.mixxer_shots.groups.remove(i)
    return True


# ------------------------------------------------------------------------------------ the program
def _rank(scene):
    """line uid -> (its place top to bottom, left out)"""
    st = scene.mixxer_shots
    gm = {g.uid: g.mute for g in st.groups}
    return {ln.uid: (i, bool(ln.mute or gm.get(ln.group, False))) for i, ln in enumerate(st.lines)}


def resolve(scene, only=None, muted=False):
    """What is on: [(b0, b1, uid)] in song order, the stretches with no camera left out (Mixxer's orbit camera).
    Where cameras on different lines overlap, the one that started last is on (the most recently started camera
    takes over; the one under it comes back when it ends); two starting together: the higher line. only: the line
    uids to look at (a group's own lines); muted: count muted lines and groups too."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return []
    rank = _rank(scene)
    act = []
    for it in st.blocks:
        r = rank.get(it.line)
        if r is None or (only is not None and it.line not in only) or (r[1] and not muted):
            continue
        a, e = float(it.b0), float(it.b1)
        if e - a > EPS:
            act.append((a, e, (round(a, 4), -r[0], it.uid), it.uid))
    if not act:
        return []
    cuts = sorted({x for a in act for x in (a[0], a[1])})
    out = []
    for i in range(len(cuts) - 1):
        a, e = cuts[i], cuts[i + 1]
        if e - a <= EPS:
            continue
        m = 0.5 * (a + e)
        best = None
        for b0, b1, key, uid in act:
            if b0 <= m < b1 and (best is None or key > best[0]):
                best = (key, uid)
        if best is None:
            continue
        if out and out[-1][2] == best[1] and abs(out[-1][1] - a) <= EPS:
            out[-1] = (out[-1][0], e, best[1])
        else:
            out.append((a, e, best[1]))
    return out


def visible(scene, uid, program=None):
    """The stretches [(b0, b1)] where a camera is on (the program)."""
    return [(a, e) for a, e, u in (program if program is not None else resolve(scene)) if u == uid]


def used(scene):
    st = getattr(scene, 'mixxer_shots', None)
    return bool(st) and any(it.shot or it.drum or it.empty or it.bpmcam or it.lights != 'OFF' for it in st.blocks)


def is_bpm(it):
    """A BPM Camera (not Drum Cam, not an Empty Camera)."""
    return it is not None and bool(it.bpmcam) and not it.drum and not it.empty and BC.shot(it.bpmcam) is not None


def has_camera(it):
    """A camera with a move of its own or a camera of its own: a shot, a BPM Camera, Drum Cam or an Empty Camera."""
    return bool(it.shot or it.drum or it.empty or it.bpmcam)


def block_at(scene, b, program=None):
    """(index, block) of the camera on at bar position b (the program), or (-1, None) (Mixxer's orbit camera)."""
    for a, e, uid in (program if program is not None else resolve(scene)):
        if a - EPS <= b < e - EPS:
            return by_uid(scene, uid)
    return -1, None


def on_line_at(scene, luid, b):
    """The camera on a line at bar position b, or None."""
    for it in blocks(scene):
        if it.line == luid and it.b0 - EPS <= b < it.b1 - EPS:
            return it
    return None


def gap_at(scene, b, line=None):
    """(lo, hi) bars of the empty stretch around bar position b: on a line, or (line None) in the program (Mixxer's
    orbit camera there), or None (a camera is there)."""
    lo, hi = song_bars(scene)
    if line is None:
        spans = [(a, e) for a, e, _u in resolve(scene)]
    else:
        spans = [(it.b0, it.b1) for it in blocks(scene) if it.line == line]
    for a, e in spans:
        if a - EPS <= b < e - EPS:
            return None
        if e <= b + EPS:
            lo = max(lo, e)
        elif a >= b - EPS:
            hi = min(hi, a)
    return (lo, hi) if hi - lo > EPS else None


def _sort(st):
    for i in range(1, len(st.blocks)):
        j = i
        while j > 0 and st.blocks[j - 1].b0 > st.blocks[j].b0 + EPS:
            st.blocks.move(j, j - 1)
            j -= 1


def _new(st, b0, b1, d=None, line=0):
    """A block added (no sorting; never keep a reference to another block across this: the list may move)."""
    it = st.blocks.add()
    it.uid = max(1, st.uid_next)
    st.uid_next = it.uid + 1
    it.b0, it.b1 = float(b0), float(b1)
    it.line = int(line)
    if d:
        _set_fields(it, d)
    return it


def carve(st, b0, b1, keep=None, line=None):
    """Room for a camera on bars b0..b1 of a line (None: every line): the other cameras there are trimmed, split in
    two or removed (the camera you move or add wins, like a region dropped over others in Logic); slivers shorter
    than MIN_BLOCK go. keep: a uid (or a set of them) left alone."""
    keep = set() if keep is None else ({keep} if isinstance(keep, int) else set(keep))
    adds, gone = [], []
    i = 0
    while i < len(st.blocks):
        it = st.blocks[i]
        if it.uid in keep or (line is not None and it.line != line) or it.b1 <= b0 + EPS or it.b0 >= b1 - EPS:
            i += 1
            continue
        if it.b0 < b0 - EPS and it.b1 > b1 + EPS:          # inside it: split in two around the new one
            adds.append((b1, it.b1, fields_of(it, refs=True), it.line))
            it.b1 = b0
        elif it.b0 < b0 - EPS:                            # over its end
            it.b1 = b0
        elif it.b1 > b1 + EPS:                            # over its start: its laps start again where it starts now
            it.b0 = b1
        else:                                             # all of it
            gone.append(it.cam if it.empty else None)
            st.blocks.remove(i)
            continue
        i += 1
    for a, e, d, ln in adds:
        _new(st, a, e, d, ln)
    i = 0
    while i < len(st.blocks):
        it = st.blocks[i]
        if it.uid not in keep and it.b1 - it.b0 < MIN_BLOCK - EPS:
            gone.append(it.cam if it.empty else None)
            st.blocks.remove(i)
            continue
        i += 1
    for cam in gone:
        _drop_empty_cam(st, cam)


def clamp_range(scene, b0, b1, min_len=MIN_BLOCK):
    """Bars b0..b1 kept inside the song, at least min_len long."""
    lo, hi = song_bars(scene)
    b0 = max(lo, min(float(b0), hi - min_len))
    b1 = min(hi, max(float(b1), b0 + min_len))
    return b0, b1


def add_block(scene, b0, b1, d=None, select_it=True, line=None, line_name=None, group=0, at=0):
    """A new camera on bars b0..b1: on its own new line (at index `at`, 0: the top; in group `group`), or on `line`
    over whatever is there on that line. -> its uid (the keys: apply)."""
    st = scene.mixxer_shots
    sync(scene)
    b0, b1 = clamp_range(scene, b0, b1)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if line is None or line_by_uid(scene, line)[1] is None:
            line = _new_line(st, line_name, group, at)
            _normalize(st)
            _recolor_clash(st, line)
        carve(st, b0, b1, line=line)
        uid = _new(st, b0, b1, d, line).uid
        _sort(st)
    finally:
        _GUARD['on'] = _g0
    if select_it:
        select(scene, uid)
    return uid


def set_range(scene, uid, b0, b1, line=None):
    """Move or resize a camera to bars b0..b1 (on `line` when given: moved there), over whatever is there on its
    line (the keys: apply)."""
    st = scene.mixxer_shots
    it = by_uid(scene, uid)[1]
    if it is None:
        return False
    src = it.line
    b0, b1 = clamp_range(scene, b0, b1)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if line is not None and line != src and line_by_uid(scene, line)[1] is not None:
            it.line = line
        dst = it.line
        carve(st, b0, b1, keep=uid, line=dst)
        it = by_uid(scene, uid)[1]
        it.b0, it.b1 = b0, b1
        _sort(st)
        if dst != src:
            _prune_lines(scene, {src})
    finally:
        _GUARD['on'] = _g0
    return True


def move_blocks(scene, uids, db, line=None):
    """Move cameras together by db bars (and onto `line` when given), over whatever is there on their lines; they
    keep their places to each other. -> True when anything moved."""
    st = scene.mixxer_shots
    its = [by_uid(scene, u)[1] for u in uids]
    its = [it for it in its if it is not None]
    if not its:
        return False
    lo, hi = song_bars(scene)
    a = min(it.b0 for it in its)
    e = max(it.b1 for it in its)
    db = max(lo - a, min(float(db), hi - e))
    keep = set(it.uid for it in its)
    src = set(it.line for it in its)
    if line is not None and line_by_uid(scene, line)[1] is None:
        line = None
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        rng = []
        for it in its:
            if line is not None:
                it.line = line
            it.b0, it.b1 = float(it.b0) + db, float(it.b1) + db
            rng.append((it.uid, it.b0, it.b1, it.line))
        for u, b0, b1, ln in rng:
            carve(st, b0, b1, keep=keep, line=ln)
        _sort(st)
        _prune_lines(scene, src - {ln for _u, _a, _e, ln in rng})
    finally:
        _GUARD['on'] = _g0
    return True


def copy_blocks(scene, uids, db, line=None):
    """Copies of cameras db bars later (Option-drag), on their lines (or on `line`). -> the copies' uids."""
    st = scene.mixxer_shots
    its = [by_uid(scene, u)[1] for u in uids]
    its = [it for it in its if it is not None]
    if not its:
        return []
    lo, hi = song_bars(scene)
    a = min(it.b0 for it in its)
    e = max(it.b1 for it in its)
    db = max(lo - a, min(float(db), hi - e))
    if line is not None and line_by_uid(scene, line)[1] is None:
        line = None
    todo = [(float(it.b0) + db, float(it.b1) + db, fields_of(it), line if line is not None else it.line,
             it.cam if it.empty else None) for it in its]
    out = []
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for b0, b1, d, ln, cam in todo:
            carve(st, b0, b1, keep=set(out), line=ln)
            nb = _new(st, b0, b1, d, ln)
            if d.get('empty'):
                nb.cam = _copy_empty_cam(scene, cam)
            out.append(nb.uid)
        _sort(st)
    finally:
        _GUARD['on'] = _g0
    return out


def copy_block(scene, uid, b0, b1, line=None):
    """A copy of a camera on bars b0..b1 (Option-drag). -> the copy's uid, or -1."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return -1
    out = copy_blocks(scene, [uid], float(b0) - float(it.b0), line=line)
    if not out:
        return -1
    if abs((float(b1) - float(b0)) - (it.b1 - it.b0)) > EPS:
        set_range(scene, out[0], b0, b1)
    select(scene, out[0])
    return out[0]


def remove_block(scene, uid, prune=True):
    """A camera goes (its Empty Camera too, unless another camera shows it); its line too when that leaves it empty
    (prune)."""
    st = scene.mixxer_shots
    i, it = by_uid(scene, uid)
    if it is None:
        return False
    ln, cam = it.line, (it.cam if it.empty else None)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        st.blocks.remove(i)
        _drop_empty_cam(st, cam)
        if prune:
            _prune_lines(scene, {ln})
    finally:
        _GUARD['on'] = _g0
    return True


def remove_blocks(scene, uids):
    n = 0
    lns = set()
    for u in list(uids):
        it = by_uid(scene, u)[1]
        if it is None:
            continue
        lns.add(it.line)
        n += bool(remove_block(scene, u, prune=False))
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        _prune_lines(scene, lns)
    finally:
        _GUARD['on'] = _g0
    return n


def split_block(scene, uid, B):
    """Cut a camera in two at bar position B: the second part a camera of its own with the same settings (its laps
    start again on B; an Empty Camera's two parts show the same camera). -> its uid, or -1."""
    st = scene.mixxer_shots
    it = by_uid(scene, uid)[1]
    if it is None or not (it.b0 + MIN_BLOCK - EPS <= B <= it.b1 - MIN_BLOCK + EPS):
        return -1
    d, e, ln = fields_of(it, refs=True), it.b1, it.line
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.b1 = B
        uid2 = _new(st, B, e, d, ln).uid
        _sort(st)
    finally:
        _GUARD['on'] = _g0
    return uid2


def section_at(scene, b):
    """The arrangement section bar position b falls in: its label picks a camera's shots, its feel times Auto laps."""
    secs = song_sections(scene)
    if not secs:
        return {'start': 0.0, 'end': 1e9, 'label': 'Main'}
    t = bar_time(scene, b) + 1e-3
    for s in secs:
        if s['start'] - 1e-3 <= t < s['end']:
            return s
    return secs[-1] if t >= secs[-1]['start'] else secs[0]


def block_label_bars(b0, b1):
    """'Bars 17-24' for bar positions 16..24 (bar numbers as Logic counts them: bar 1 is position 0)."""
    a = int(math.floor(b0 + EPS)) + 1
    e = int(math.ceil(b1 - EPS))
    return 'Bar %d' % a if e <= a else 'Bars %d-%d' % (a, e)


def block_label(scene, it):
    return block_label_bars(it.b0, it.b1)


def clip_name(it):
    """What a camera is, in a few words."""
    from .shots import label as shot_label
    if it is None:
        return 'Orbit camera'
    if it.empty:
        return 'Empty Camera' + (' · %s' % it.cam.name if it.cam is not None and it.cam.name != 'Empty Camera'
                                 else '')
    if it.drum:
        return 'Drum Cam · %s' % DC.PRESET_NAMES.get(it.drum_preset, it.drum_preset)
    if it.bpmcam:
        return BC.label(it.bpmcam)
    if it.shot:
        return shot_label(it.shot)
    return 'Orbit camera'


def fmt_bars(N):
    """1 -> '1 bar', 1.5 -> '1½ bars', 0.5 -> '½ bar'."""
    N = float(N)
    if abs(N - 0.5) < 1e-6:
        return '½ bar'
    whole = int(math.floor(N + 1e-6))
    half = abs(N - whole - 0.5) < 1e-6
    txt = ('%d' % whole) + ('½' if half else '') if (half or abs(N - whole) < 1e-6) else '%g' % N
    return txt + (' bar' if abs(N - 1.0) < 1e-6 else ' bars')


# ------------------------------------------------------------------------------------ Empty Cameras
def _picture_at(scene, frame=None):
    """(world matrix, the camera's data) of what the scene's camera shows at a frame (now: None)."""
    src = scene.camera
    if frame is not None and int(frame) != scene.frame_current:
        cur = scene.frame_current
        try:
            scene.frame_set(int(frame))
            src = scene.camera
            return _picture_now(src)
        finally:
            scene.frame_set(cur)
    return _picture_now(src)


def _picture_now(src):
    if src is None:
        return None, None
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = src.evaluated_get(dg)
        return ev.matrix_world.copy(), ev.data
    except Exception:
        return src.matrix_world.copy(), src.data


CAM_ATTRS = ('type', 'lens', 'ortho_scale', 'sensor_fit', 'sensor_width', 'sensor_height', 'clip_start', 'clip_end',
             'shift_x', 'shift_y')


def new_empty_cam(scene, frame=None, name='Empty Camera'):
    """A plain camera with no keys, showing what the song's camera shows at the frame (the playhead: None), in the
    collection Mixxer's orbit camera is in. Move it yourself (the Studio's monitor: Lock Camera to View)."""
    mw, sd = _picture_at(scene, frame)
    cd = bpy.data.cameras.new(name)
    if sd is not None:
        for a in CAM_ATTRS:
            try:
                setattr(cd, a, getattr(sd, a))
            except Exception:
                pass
        try:
            cd.dof.use_dof = bool(sd.dof.use_dof)
            cd.dof.focus_distance = float(sd.dof.focus_distance)
            cd.dof.aperture_fstop = float(sd.dof.aperture_fstop)
        except Exception:
            pass
    o = bpy.data.objects.new(name, cd)
    r0 = bpy.data.objects.get('CAM_Mixxer')
    coll = r0.users_collection[0] if r0 is not None and r0.users_collection else scene.collection
    coll.objects.link(o)
    if mw is not None:
        o.matrix_world = mw
    else:
        o.location = (0.0, -12.0, 2.0)
        o.rotation_euler = (math.radians(84.0), 0.0, 0.0)
    o[EMPTY_TAG] = 1
    return o


def _copy_empty_cam(scene, cam):
    """A copy of an Empty Camera (an Option-drag copy of its camera gets a camera of its own)."""
    if cam is None:
        return new_empty_cam(scene)
    o = cam.copy()
    if cam.data is not None:
        o.data = cam.data.copy()
    for idb, src in ((o, cam), (o.data, cam.data)):
        ad = getattr(src, 'animation_data', None) if src is not None else None
        if ad is not None and ad.action is not None and idb is not None:
            try:
                idb.animation_data.action = ad.action.copy()
            except Exception:
                pass
    for c in (cam.users_collection or [scene.collection]):
        try:
            c.objects.link(o)
        except Exception:
            pass
        break
    return o


def _drop_empty_cam(st, cam):
    """An Empty Camera no camera shows any more goes (cameras you made yourself are never touched)."""
    if cam is None or not cam.get(EMPTY_TAG):
        return
    try:
        if any(it.empty and it.cam == cam for it in st.blocks):
            return
        data = cam.data
        bpy.data.objects.remove(cam)
        if data is not None and data.users == 0:
            bpy.data.cameras.remove(data)
    except Exception as e:
        print('Mixxer Empty Camera:', e)


def empty_cam(scene, it, make=True):
    """The camera an Empty Camera shows (made again, where the picture is now, if it was deleted)."""
    cam = it.cam
    if cam is not None and scene.objects.get(cam.name) is not None:
        return cam
    if not make:
        return None
    cam = new_empty_cam(scene)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.cam = cam
    finally:
        _GUARD['on'] = _g0
    return cam


def add_empty(scene, b, length=None, b1=None, line=None, at=0, group=0):
    """An Empty Camera from the bar line at bar position b (add_range: one bar), on its own new line (at index `at`,
    in group `group`) or on `line`, showing what the song shows there now (you move it from there). -> its uid, or
    -1."""
    B, e, _cur = add_range(scene, b, length, line=line)
    if b1 is not None:
        e = float(b1)
    if e - B < MIN_BLOCK - EPS:
        return -1
    f = transport.frame_at(scene, bar_time(scene, B) + 1e-3)
    cam = new_empty_cam(scene, frame=f)
    uid = add_block(scene, B, e, dict(shot='', empty=True, drum=False, lap_auto=False, lap=1.0), line=line,
                    at=at, group=group)
    it = by_uid(scene, uid)[1]
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.cam = cam
    finally:
        _GUARD['on'] = _g0
    return uid


def make_empty(scene, uid):
    """A camera becomes an Empty Camera where it is (its picture at its first frame now). -> True when done."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return False
    if it.empty:
        return True
    f = transport.frame_at(scene, bar_time(scene, it.b0) + 1e-3)
    cam = new_empty_cam(scene, frame=f)
    it = by_uid(scene, uid)[1]
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.empty, it.drum, it.shot, it.bpmcam = True, False, '', ''
        it.cam = cam
    finally:
        _GUARD['on'] = _g0
    return True


# ====================================================================================== the subject
def _subject_objects(scene):
    st = scene.mixxer_shots
    if st.subject == 'OBJECT' and st.subject_obj is not None and scene.objects.get(st.subject_obj.name):
        ob = st.subject_obj
        top = ob
        while top.parent is not None:
            top = top.parent
        return [top] + list(top.children_recursive), ob
    from .viz import layers
    objs = [o for o in layers.layer_objects() if not o.hide_render and o.visible_get()]
    return objs, None


def _corners(objs, dg, cap=6000):
    """Points on the subject (world): its evaluated vertices (up to `cap` per object, evenly picked), or the corners
    of its box when it has no mesh."""
    pts = []
    for o in objs:
        if o.type not in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD', 'VOLUME'):
            continue
        ev = o.evaluated_get(dg)
        mw = np.asarray(ev.matrix_world, dtype=np.float64)
        co = None
        try:
            me = ev.to_mesh()
            n = len(me.vertices)
            if n:
                co = np.empty(3 * n, dtype=np.float32)
                me.vertices.foreach_get('co', co)
                co = co.reshape(-1, 3)[::max(1, n // cap)]
            ev.to_mesh_clear()
        except Exception:
            co = None
        if co is None or not len(co):
            co = np.asarray([tuple(c) for c in ev.bound_box], dtype=np.float64)
        w = co @ mw[:3, :3].T + mw[:3, 3]
        pts.append(w)
    return np.concatenate(pts) if pts else np.zeros((0, 3))


def _rig_front():
    """The way Mixxer's orbit camera looks at the stage: its eye sits at -Y turned by the orbit's base angle."""
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    off = 0.0
    if ctrl is not None:
        raw = ctrl.get('mx_scene_cam_base')
        try:
            off = float(json.loads(raw).get('orbit_offset', 0.0)) if raw else float(ctrl.get('orbit_offset', 0.0))
        except Exception:
            off = 0.0
    return math.radians(-90.0 + off)


def _rig_frame_width():
    """How wide the Look's own camera frames the stage (m), from its distance and lens, or None."""
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        return None
    raw = ctrl.get('mx_scene_cam_base')
    try:
        d = json.loads(raw) if raw else {}
    except Exception:
        d = {}
    R = float(d.get('radius', ctrl.get('radius', 11.0)))
    lens = float(d.get('lens', ctrl.get('lens', 32.0)))
    return 2.0 * R * 18.0 / max(lens, 1.0)


def fit_subject(scene, frames=None):
    """Measure the subject's box (its floor centre, front and size) and keep it with the settings: the shots and
    lights are framed on that box until the subject or the Look changes."""
    st = scene.mixxer_shots
    objs, ob = _subject_objects(scene)
    vl = bpy.context.view_layer if bpy.context.scene == scene else scene.view_layers[0]
    cur = scene.frame_current
    if frames is None:
        n0, n1 = scene.frame_start, scene.frame_end
        frames = sorted(set([cur, int(n0 + 0.3 * (n1 - n0)), int(n0 + 0.6 * (n1 - n0))]))
    pts = []
    try:
        for f in frames:
            if f != scene.frame_current:
                scene.frame_current = f
                vl.update()
            pts.append(_corners(objs, vl.depsgraph))
    finally:
        if scene.frame_current != cur:
            scene.frame_current = cur
            vl.update()
    pts = np.concatenate(pts) if pts else np.zeros((0, 3))
    if len(pts) and bpy.data.objects.get('MX_CamCtrl') is not None:
        pts = pts[pts[:, 2] >= FLOOR_Z - 0.05]          # what hangs below Mixxer's floor is never seen
    if st.front == 'AUTO':
        h = _rig_front() if ob is None else (ob.matrix_world.to_euler('XYZ').z - math.pi / 2.0)
    else:
        yaw = 0.0 if ob is None else ob.matrix_world.to_euler('XYZ').z
        h = yaw + math.radians(FRONT_DEG[st.front])
    if not len(pts):
        base, size = Vector((0.0, 0.0, FLOOR_Z)), (6.0, 2.0, 3.0)
    else:
        F = np.array((math.cos(h), math.sin(h), 0.0))
        L = np.array((-math.sin(h), math.cos(h), 0.0))
        xs, ys, zs = pts @ F, pts @ L, pts[:, 2]
        # the subject's body: a stray far vertex (a long trail's end) does not stretch the box
        q = (0.5, 99.5) if ob is None else (0.0, 100.0)
        x0, x1 = np.percentile(xs, q)
        y0, y1 = np.percentile(ys, q)
        z0, z1 = float(np.min(zs)), float(np.percentile(zs, q[1]))
        if ob is None:
            # visualizers trail far back and wide: no wider or deeper than what the Look's own camera frames
            cap = _rig_frame_width()
            if cap:
                cy = 0.5 * (y0 + y1)
                hy = min(0.5 * (y1 - y0), 0.3 * cap)
                x0 = max(x0, x1 - 0.6 * cap)             # from the front (the camera's side) back
                y0, y1 = cy - hy, cy + hy
        c = F * (0.5 * (x0 + x1)) + L * (0.5 * (y0 + y1))
        base = Vector((float(c[0]), float(c[1]), z0))
        size = (max(float(x1 - x0), 0.1), max(float(y1 - y0), 0.1), max(z1 - z0, 0.1))
    size = tuple(_quant(v) for v in size)
    head = headroom(scene, base, h, size)
    reach = _rig_reach(base, size)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        st.box_base = tuple(base)
        st.box_size = size
        st.box_heading = h
        st.box_head = head
        st.box_reach = reach
    finally:
        _GUARD['on'] = _g0
    return base, h, size


def _rig_reach(base, size):
    """How far Mixxer's orbit camera (the Look's own framing) is from the subject's centre, or 0.0."""
    cam = bpy.data.objects.get('CAM_Mixxer')
    if cam is None:
        return 0.0
    c = Vector((base[0], base[1], base[2] + 0.45 * size[2]))
    return float((cam.matrix_world.translation - c).length)


def headroom(scene, base, heading, size):
    """The lowest thing of the set (Mixxer's environment) over the subject: world z of the lowest mesh hanging
    above its top within its footprint (and a margin), or 0.0 when the sky is open."""
    try:
        from .viz import envs
        objs = [o for o in envs.env_objects() if o.type in ('MESH', 'CURVE', 'FONT', 'CURVES') and
                not o.hide_render]
    except Exception:
        return 0.0
    if not objs:
        return 0.0
    try:
        dg = bpy.context.evaluated_depsgraph_get()
    except Exception:
        dg = None
    F = np.array((math.cos(heading), math.sin(heading)))
    L = np.array((-math.sin(heading), math.cos(heading)))
    c = np.array((base[0], base[1]))
    corners = [c + F * sx * 0.65 * size[0] + L * sy * 0.65 * size[1] for sx in (-1, 1) for sy in (-1, 1)]
    x0, y0 = np.min(corners, axis=0)
    x1, y1 = np.max(corners, axis=0)
    top = float(base[2]) + float(size[2])
    low = None
    for o in objs:
        try:
            ev = o.evaluated_get(dg) if dg is not None else o
            M = ev.matrix_world
            pts = np.array([tuple(M @ Vector(b)) for b in ev.bound_box])
        except Exception:
            continue
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        if lo[2] <= top + 0.5 or hi[0] < x0 or lo[0] > x1 or hi[1] < y0 or lo[1] > y1:
            continue
        low = float(lo[2]) if low is None else min(low, float(lo[2]))
    return low or 0.0


def lift_deg(size):
    """A Look without a band of its own (one of your My Looks, a model): looked down at by at least this much
    (degrees): 20 when it is flat (its height under a sixth of its width), easing to 0 when it is about half as
    tall as it is wide."""
    flat = float(size[2]) / max(float(size[0]), float(size[1]), 1e-3)
    return FIT_LIFT * min(1.0, max(0.0, (0.45 - flat) / 0.3))


def look_band(scene, size):
    """(lowest, highest) camera height in degrees for the scene's Look (layers.CAM_BAND), else the flatness rule."""
    try:
        from .viz import layers
        b = layers.CAM_BAND.get(scene.get('mx_look', ''))
        if b:
            return float(b[0]), float(b[1])
    except Exception:
        pass
    return lift_deg(size), 90.0


def look_sector(scene):
    """How far round from its front (degrees) a camera may go for the scene's Look (layers.CAM_FRONT), or 0: any
    way (a round Look)."""
    try:
        from .viz import layers
        return float(layers.CAM_FRONT.get(scene.get('mx_look', ''), 0.0))
    except Exception:
        return 0.0


def _fold_azimuth(a, sector):
    """A camera's angle round the subject (radians, 0 = in front) for a Look that faces one way: behind comes back
    round the front (mirrored), then unchanged up to half the sector and eased onto its edge beyond (never quite
    stopping, so a turntable sways)."""
    if abs(a) > math.pi / 2:
        a = math.copysign(math.pi - abs(a), a)
    S = math.radians(sector)
    K = 0.5 * S
    x = abs(a)
    if x <= K:
        return a
    return math.copysign(K + (S - K) * math.tanh((x - K) / (S - K)), a)


def _soft_band(e, lo, hi, k):
    """e eased into lo..hi: unchanged well inside, approaching an edge it bends onto it (softplus)."""
    if lo > -math.pi / 2:
        x = (e - lo) / k
        e = lo + k * (math.log1p(math.exp(x)) if x < 30.0 else x)
    if hi < math.pi / 2:
        x = (hi - e) / k
        e = hi - k * (math.log1p(math.exp(x)) if x < 30.0 else x)
    return e


def _fit_rows(rows, base, size, band, head, ortho=False, heading=0.0, reach=0.0, sector=0.0):
    """Fit Shots to the Look: each key's camera turned up or down round the subject's centre into the Look's band
    of heights (`band`: lowest, highest in degrees; softly: a camera well inside it is unchanged; distance, aim
    and the move stay; a camera right above the centre tips toward the subject's front), for a Look that faces one
    way turned round the vertical through the centre to within `sector` degrees of its front (0: any way; see
    _fold_azimuth), then kept under the set's lowest thing over the subject (`head`, world z; 0: none) by sliding
    it along its view and widening its lens to keep the framing (its focus distance follows)."""
    from mathutils import Quaternion
    r = np.array(rows, dtype=np.float64, copy=True)
    c = np.array([base[0], base[1], base[2] + 0.45 * size[2]])
    fx, fy = math.cos(heading), math.sin(heading)
    up = Vector((0.0, 0.0, 1.0))
    lo, hi = math.radians(max(-89.0, band[0])), math.radians(min(89.9, band[1]))
    k = math.radians(FIT_SOFT)
    use_band = band[0] > -89.0 or band[1] < 89.9
    zmax = head - HEAD_GAP if head else None
    for i in range(len(r)):
        p = r[i, 0:3].copy()
        q = Quaternion(r[i, 3:7])
        if use_band:
            v = p - c
            dist = float(np.linalg.norm(v))
            hd = math.hypot(v[0], v[1])
            if dist > 1e-6:
                e = math.atan2(v[2], hd)
                e2 = _soft_band(e, lo, hi, k)
                d = e2 - e
                if abs(d) > 1e-6:
                    if hd > 1e-3 * dist:
                        ux, uy = v[0] / hd, v[1] / hd
                    else:                                  # straight above: toward the front
                        ux, uy = math.cos(heading), math.sin(heading)
                    R = Quaternion(Vector((uy, -ux, 0.0)), d)        # about cross(horizontal direction, up)
                    v = np.array(R @ Vector(v))
                    q = R @ q
                    cap = 1.15 * reach
                    if d < 0.0 and cap > 1.0 and dist > cap:      # turned down from far above: in from the
                        if not ortho:                             # set's walls, the lens widened to match
                            r[i, 7] = max(10.0, r[i, 7] * cap / dist)
                        if r[i, 11] > 0.0:
                            r[i, 11] = max(0.1, r[i, 11] - (dist - cap))
                        v = v * (cap / dist)
                    p = c + v
        if sector > 0.0:
            v = p - c
            if math.hypot(v[0], v[1]) > 1e-3:
                a = math.atan2(-fy * v[0] + fx * v[1], fx * v[0] + fy * v[1])
                d = _fold_azimuth(a, sector) - a
                if abs(d) > 1e-7:
                    R = Quaternion(up, d)
                    p = c + np.array(R @ Vector(v))
                    q = R @ q
        if zmax is not None and p[2] > zmax:
            f = np.array(q @ Vector((0.0, 0.0, -1.0)))
            if f[2] < -0.25:
                t = (zmax - p[2]) / f[2]                 # along the view, toward the subject
                if not ortho:
                    dd = float(np.dot(c - p, f))
                    if dd > t + 0.5:
                        r[i, 7] = max(10.0, r[i, 7] * (dd - t) / dd)
                    if r[i, 11] > 0.0:
                        r[i, 11] = max(0.1, r[i, 11] - t)
                p = p + t * f
            else:
                p[2] = zmax
        r[i, 0:3] = p
        r[i, 3:7] = (q.w, q.x, q.y, q.z)
    return r


def _fit_migrate(scene):
    """Fit Shots to the Look is on for new scenes; a scene that had section cameras before it keeps its framing
    (the switch off) until you switch it on."""
    st = scene.mixxer_shots
    if 'fit_look' in st.keys():
        return
    try:
        had = bool(json.loads(scene.get('mx_shot_runs', '[]') or '[]'))
    except Exception:
        had = False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        st.fit_look = not had
    finally:
        _GUARD['on'] = _g0


def _quant(v):
    """Sizes in 2 % steps: a visualizer's box that breathes a little with the audio keeps its recordings."""
    return float(math.exp(round(math.log(max(v, 0.02)) / math.log(1.02)) * math.log(1.02)))


def subject(scene):
    st = scene.mixxer_shots
    if min(st.box_size) <= 0.0:
        fit_subject(scene)
    return Vector(st.box_base), float(st.box_heading), tuple(st.box_size)


# ====================================================================================== the song's clock
def grid(scene):
    info = bake.song_cached(scene) or {}
    b = info.get('beats') or {}
    g = transport.grid_cache(scene)
    return RT.Grid(bt=g['bt'], pos=g['pos'], b0=g['b0'], fps=transport.fps(scene),
                   start_frame=transport.start_frame(scene), bpm=float(b.get('bpm', 120.0) or 120.0),
                   bpb=transport.bpb(scene), beat0_time=float(b.get('beat0_time', 0.0) or 0.0))


def felt_speed(scene, sec):
    """How much faster than its own speed a section's Auto shot goes: 1, or with Feel-based timing (songfeel.py)
    the section's feel times its intensity (retime.felt_speed)."""
    from . import songfeel
    if not songfeel.timing_on(scene):
        return 1.0
    f, inten = songfeel.section_feel(scene, sec)
    return RT.felt_speed(f, inten)


def felt_factor_at(scene, b):
    """The feel (0.5 half time, 1, 2 double time) of the part of the song playing at bar position b, with Feel-based
    timing on; 1 otherwise."""
    from . import songfeel
    if not songfeel.timing_on(scene) or not songfeel.measured(scene):
        return 1.0
    return songfeel.feel_at(scene, float(bar_time(scene, b)))


def auto_speed(scene, it):
    """How much faster than as made a camera's Auto laps go: a music shot on the beat (beat_lock) at the felt tempo's
    octave only (its cuts on the song's beats, half bars, bars); another shot at its section's felt speed (feel x
    intensity, Feel-based timing)."""
    if getattr(it, 'beat_lock', False):
        return felt_factor_at(scene, float(it.b0) + EPS)
    return felt_speed(scene, section_at(scene, it.b0))


def plan(scene, it, G, shot):
    """(F0, F1, B0, N, bar_s) of a camera block's shot: its frames, the bar line its laps start on, bars per lap,
    the bar's length (s)."""
    F0 = max(transport.start_frame(scene), transport.frame_at(scene, float(G.time_at_bar(float(it.b0)))))
    F1 = min(transport.frame_at(scene, float(G.time_at_bar(float(it.b1)))) - 1, scene.frame_end)
    B0 = float(round(float(it.b0)))
    nb = max(1.0, float(it.b1) - B0)
    bar_s = G.bar_seconds(B0, min(nb, 8))
    if it.lap_auto:
        from . import shots as SH
        sb = SH.shot_beats(it.shot) if getattr(it, 'beat_lock', False) else None    # (laps of its whole beats)
        N = RT.auto_bars(shot, bar_s, auto_speed(scene, it), beats=sb)
    else:
        N = max(0.5, float(it.lap))
    return F0, F1, B0, N, bar_s


class _Native:
    """A shot's length without its recording (library frames): enough for Auto and the speed."""

    def __init__(self, code):
        s = shot_info(code) or {}
        self.n = int(s.get('frames', 90))

    def native_seconds(self):
        return self.n / RT.SHOT_FPS


def lap_info(scene, uid):
    """For the Camera track: (first lap's start bar, bars per lap, the camera's end bar) of a camera's shot, or None
    (no shot, or Drum Cam)."""
    it = by_uid(scene, uid)[1]
    if it is None or not it.shot or it.drum or shot_info(it.shot) is None:
        return None
    F0, F1, B0, N, bar_s = plan(scene, it, grid(scene), _Native(it.shot))
    return B0 + float(it.offset), N, float(it.b1)


def lap_now(scene, it):
    """Bars per lap a camera's shot has now (Auto's too), or None."""
    if it is None or not it.shot or shot_info(it.shot) is None:
        return None
    return plan(scene, it, grid(scene), _Native(it.shot))[3]


def describe(scene, uid):
    """A line about a camera's shot: its laps and speed against the shot's own timing."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return ''
    if it.empty:
        return 'Empty Camera%s  ·  no keys: place it yourself (3D view, or the monitor with Lock Camera to View)' % (
            ' "%s"' % it.cam.name if it.cam is not None else '')
    if it.drum:
        n = sum(1 for c in drum_clips(scene) if c.get('index') == it.uid)
        return 'Drum Cam  ·  %s  ·  %d cut%s' % (DC.PRESET_NAMES.get(it.drum_preset, it.drum_preset), n,
                                                 '' if n == 1 else 's')
    if is_bpm(it):
        return bpm_describe(scene, it)
    if not it.shot:
        return ''
    s = shot_info(it.shot)
    if s is None:
        return 'Unknown shot %s' % it.shot
    sh = _Native(it.shot)
    F0, F1, B0, N, bar_s = plan(scene, it, grid(scene), sh)
    sp = RT.speed_of(sh, N, bar_s)
    auto = ''
    if it.lap_auto:
        fs = auto_speed(scene, it)
        if it.beat_lock:
            auto = ' (Auto, on the beat%s)' % ('' if fs == 1.0 else ', felt %s' % ('half time' if fs < 1.0 else
                                                                                    'double time'))
        else:
            auto = ' (Auto)' if fs == 1.0 else ' (Auto, felt %.2fx)' % fs
    return '%s a lap%s  ·  %.2fx its own speed%s' % (fmt_bars(N), auto, sp,
                                                     '  ·  loops' if 'loop' in s.get('desc', '').lower() or
                                                     'seamless' in s.get('desc', '').lower() else '')


def faster(scene, uid, f):
    """×2 (f = 2: twice as fast, half the bars a lap) or ½ (f = 0.5: twice the bars a lap) on a camera's shot, from
    the laps it has now (Auto's included), in half bars from ½ to 64. -> the new bars per lap, or None."""
    it = by_uid(scene, uid)[1]
    N = lap_now(scene, it)
    if N is None:
        return None
    from . import shots as SH
    if getattr(it, 'beat_lock', False) and SH.shot_beats(it.shot):
        new = max(0.5, min(64.0, float(N) / float(f)))   # (on the beat: exactly, so its beats stay on beats)
    else:
        new = max(0.5, min(64.0, round(float(N) / float(f) * 2.0) / 2.0))
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.lap_auto = False
        it.lap = new
    finally:
        _GUARD['on'] = _g0
    return new


# ====================================================================================== which shot
SHOT_ORDER = ('Drop', 'Main', 'Chorus', 'Build', 'Groove', 'Verse', 'Intro', 'Break', 'Bridge', 'Outro')


def usable(scene, code):
    """A shot that is in the library and has not failed to record for this subject."""
    if not code or shot_info(code) is None:
        return False
    st = scene.mixxer_shots
    size = tuple(st.box_size) if min(st.box_size) > 0 else (6.0, 2.0, 3.0)
    try:
        return sampler.key_of(code, sampler.norm(code, size)[0]) not in sampler.FAILED
    except Exception:
        return True


def pace_at(scene, b, b1=None):
    """The pace of the music at bars b..b1 (without b1: the 4 bars from b): 0 calm, 1 medium, 2 fast
    (shots.pace_class: its intensity, else its section's label; felt half / double time a step either way, with
    Feel-based timing). Auto Shots measures each of its stretches the same way."""
    from . import shots as SH
    from . import songfeel
    sec = section_at(scene, b)
    lab = (sec.get('label') or 'Main').title()
    e = float(b1) if b1 is not None and float(b1) > b + EPS else b + 4.0
    measured = songfeel.measured(scene)
    inten = _part_intensity(scene, b, e) if measured else None
    factor = 1.0
    if measured and songfeel.timing_on(scene):
        factor = songfeel.feel_at(scene, float(bar_time(scene, b)), float(bar_time(scene, e)))
    return SH.pace_class(lab, inten, factor)


def shot_pool(scene, b):
    """The shots for a camera starting on bar position b, best first: your favourites of the pace there (Prefer My
    Favourites; Only Use Favourites: nothing else), then the ones that suit its section (its label; with Feel-based
    timing those of its intensity first), then the other sections' shots of the same pace, then the rest of Auto
    Shots' shots."""
    from . import shots as SH
    from . import songfeel
    from .engine import feel as FE
    from .shots import AUTO_TIER
    st = scene.mixxer_shots
    favs = []
    if st.auto_prefer_favs or st.auto_only_favs:
        allf = [c for c in SH.favourites() if usable(scene, c)]
        cls = pace_at(scene, b)
        favs = [c for c in allf if SH.shot_class(c) == cls]
        if st.auto_only_favs and allf:
            return favs + sorted((c for c in allf if c not in favs), key=lambda c: abs(SH.shot_class(c) - cls))
    sec = section_at(scene, b)
    lab = (sec.get('label') or 'Main').title()
    own = list(AUTO.get(lab, AUTO['Main']))
    tier = None
    if songfeel.timing_on(scene) and songfeel.measured(scene):
        try:
            tier = FE.tier(songfeel.section_feel(scene, sec)[1])
        except Exception:
            tier = None
    if tier is not None:
        own = [c for c in own if AUTO_TIER.get(c, 'mid') == tier] + \
            [c for c in own if AUTO_TIER.get(c, 'mid') != tier]
    rest = [c for lb in SHOT_ORDER for c in AUTO.get(lb, []) if c not in own]
    if tier is not None:
        rest = [c for c in rest if AUTO_TIER.get(c, 'mid') == tier] + \
            [c for c in rest if AUTO_TIER.get(c, 'mid') != tier]
    return [c for c in dict.fromkeys(favs + own + rest) if usable(scene, c)]


def _neighbours(scene, uid):
    """The shots on just before and just after a camera (in the program)."""
    it = by_uid(scene, uid)[1]
    out = set()
    if it is None:
        return out
    prog = resolve(scene)
    segs = [(a, e) for a, e, u in prog if u == uid] or [(it.b0, it.b1)]
    for a, e in (segs[0], segs[-1]):
        for b in (a - 2 * EPS, e + EPS):
            nb = block_at(scene, b, prog)[1]
            if nb is not None and nb.uid != uid:
                out.add(nb.shot)
                if nb.bpmcam:
                    out.add(nb.bpmcam)
    return out


def next_shot(scene, uid, step=1):
    """Shift-click: another shot for a camera, the next of its pool after the one it has (not the cameras' next to
    it), round and round."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return ''
    pool = shot_pool(scene, it.b0)
    if not pool:
        return it.shot
    avoid = _neighbours(scene, uid)
    k = pool.index(it.shot) if it.shot in pool else -1
    for j in range(1, len(pool) + 1):
        c = pool[(k + j * step) % len(pool)]
        if c != it.shot and c not in avoid:
            return c
    return pool[(k + step) % len(pool)]


def suggest(scene, b0, b1):
    """A shot for a new camera on bars b0..b1: the first of its pool that isn't on just before it, under it or just
    after it."""
    pool = shot_pool(scene, b0)
    prog = resolve(scene)
    avoid = set()
    for b in (b0 - 2 * EPS, b0 + EPS, b1 + EPS):
        it = block_at(scene, b, prog)[1]
        if it is not None:
            avoid.add(it.shot)
    return next((c for c in pool if c not in avoid), pool[0] if pool else '')


def swap(scene, uid, code=None):
    """Shift-click: a camera gets another shot (code, or the next of its pool), keeping its bars, laps (Auto or
    its length), mirror and lights; a Drum Cam camera goes to its next preset instead; an Empty Camera stays as it
    is unless a shot is given (it then becomes that shot). -> what it has now."""
    st = scene.mixxer_shots
    it = by_uid(scene, uid)[1]
    if it is None:
        return ''
    if it.empty and code is None:
        return 'Empty Camera'
    if code is not None and BC.is_bpm(code):              # a BPM Camera given ('BPM:MB15')
        return BC.strip(code) if make_bpm(scene, uid, code) else ''
    if is_bpm(it) and code is None:                       # a BPM Camera: the next of its group
        new = bpm_next(scene, uid)
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            it.bpmcam = new
        finally:
            _GUARD['on'] = _g0
        return new
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if it.bpmcam and code is not None:                # a Machine Shot given to a BPM Camera: a shot again
            it.bpmcam = ''
        if it.drum and code is None:
            keys = [k for k, _l, _d in DC.PRESETS]
            it.drum_preset = keys[(keys.index(it.drum_preset) + 1) % len(keys)] if it.drum_preset in keys else keys[0]
            return 'Drum Cam · %s' % DC.PRESET_NAMES.get(it.drum_preset, it.drum_preset)
        new = code if code is not None else next_shot(scene, uid)
        if new and (not it.shot or it.empty) and code is None:
            it.lap_auto, it.lap = False, 1.0             # (the orbit camera with lights getting a shot: 1 bar a lap)
        if new and it.shot and not it.empty and is_music(new) != is_music(it.shot):
            # a music shot comes in on the beat (Auto); another after one: one lap a bar
            it.lap_auto, it.lap = is_music(new), 1.0
        if new:
            it.beat_lock = is_music(new)
        if it.empty:
            cam = it.cam
            it.empty = False
            it.cam = None
            it.lap_auto, it.lap = False, 1.0
            _drop_empty_cam(st, cam)
            it = by_uid(scene, uid)[1]
        it.drum = False
        it.shot = new
    finally:
        _GUARD['on'] = _g0
    return new


NEW_BARS = 1.0          # a new camera (+, a shot dragged in, the Empty Camera): one bar unless New Cameras says more
NEW_BAR_CHOICES = (1, 2, 4, 8)


def new_bars(scene):
    """How long a new camera is, in bars (New Cameras: 1, 2, 4 or 8; drag its end for more or less)."""
    st = getattr(scene, 'mixxer_shots', None)
    try:
        return float(st.new_bars) if st is not None else NEW_BARS
    except (TypeError, ValueError):
        return NEW_BARS


def new_bars_text(scene, adj=True):
    """'one-bar' / '4-bar' (adj) or '1 bar' / '4 bars': how long a new camera is, for the hints."""
    n = int(new_bars(scene))
    if adj:
        return 'one-bar' if n == 1 else '%d-bar' % n
    return '1 bar' if n == 1 else '%d bars' % n


def a_new_camera(scene, cap=False):
    """'a one-bar camera' / 'an 8-bar camera' (cap: 'A ...', 'An ...')."""
    t = new_bars_text(scene)
    art = 'an' if t[0] == '8' else 'a'
    return '%s %s camera' % (art.capitalize() if cap else art, t)


def set_length(scene, uids, bars):
    """Cameras made `bars` bars long from where they start (inside the song; over whatever is next on their line).
    -> how many changed."""
    n = 0
    lo, hi = song_bars(scene)
    for u in list(uids):
        it = by_uid(scene, u)[1]
        if it is None:
            continue
        b0 = float(it.b0)
        if abs(b0 - lo) < EPS and abs(b0 - round(b0)) > EPS:     # (from the song's first moment: to a bar line, as
            e = float(math.floor(b0 + EPS)) + float(bars)         # a new camera there)
        else:
            e = b0 + float(bars)
        e = min(e, hi)
        if abs(e - it.b1) < EPS or e - b0 < MIN_BLOCK - EPS:
            continue
        if set_range(scene, u, b0, e):
            n += 1
    return n


def is_music(code):
    """A shot cut to a tempo (the Music category's M shots; cut shots made at a tempo): its cuts, snaps and whips
    fall on its own beats, so it comes in beat-matched (Bars per Lap Auto) rather than one lap a bar."""
    s = shot_info(code) if code else None
    return bool(s and s.get('bpm'))


def add_range(scene, b, length=None, line=None):
    """Where a new camera for bar position b goes: (start, end, the camera it lands on or None). It starts on the
    bar line at b (the song's first moment when that is before it) and runs to the next bar line: one bar (`length`
    bars when given). On a line it stops where the line's next camera starts (landing on a camera there, it cuts it
    round). The camera it lands on: the one there on the line, or (a new line) the one on at b."""
    lo, hi = song_bars(scene)
    B = float(math.floor(b + EPS))
    B = max(lo, min(B, hi - MIN_BLOCK))
    if length is None:                          # New Cameras (1 / 2 / 4 / 8 bars, from the song's first moment: to
        e = float(math.floor(B + EPS)) + new_bars(scene)        # that many bar lines on)
    else:
        e = B + float(length)
    if line is None:
        cur = block_at(scene, B + EPS)[1]
    else:
        cur = on_line_at(scene, line, B + EPS)
        if cur is None:
            g = gap_at(scene, B + EPS, line=line)
            if g is not None:
                e = min(e, g[1])
    return B, min(e, hi), cur


def add_here(scene, b, length=None, b1=None, line=None, code=None, at=0, group=0):
    """+: a new one-bar camera from the bar line at bar position b (add_range; to bar b1 when given) on its own new
    line (at index `at`, 0: the top; in group `group`) or on `line`, synced to the bars: one lap a bar (a music shot:
    beat-matched, Bars per Lap Auto), the shot `code` or the first of its section's shots that isn't on next to it;
    it keeps the beat lights of the camera it lands on. -> its uid, or -1."""
    B, e, cur = add_range(scene, b, length, line=line)
    if b1 is not None:
        e = float(b1)
    if e - B < MIN_BLOCK - EPS:
        return -1
    if code and BC.is_bpm(code):                          # a BPM Camera ('BPM:MB15'): built from the beats there
        if not bpm_usable(scene, code):
            return -1
        d = dict(shot='', bpmcam=BC.strip(code), energy=1.0, lap_auto=False, lap=1.0, mirror=False, drum=False,
                 beat_lock=False)
    else:
        shot = code if code and shot_info(code) is not None else suggest(scene, B, e)
        d = dict(shot=shot, lap_auto=is_music(shot), lap=1.0, mirror=False, drum=False, beat_lock=is_music(shot))
    if cur is not None:
        for k in ('lights', 'trigger', 'color', 'power'):
            d[k] = tuple(getattr(cur, k)) if k == 'color' else getattr(cur, k)
    return add_block(scene, B, e, d, line=line, at=at, group=group)


def snap(scene, b, step=1.0, also=(), uid=None):
    """Bar position b snapped: the nearest bar line (step: 1; a beat: 1 / beats per bar), the song's first and last
    moment, or another camera's start or end (also: more bar positions)."""
    lo, hi = song_bars(scene)
    c = [round(float(b) / step) * step, lo, hi] + list(also)
    for it in blocks(scene):
        if uid is None or it.uid != uid:
            c += [it.b0, it.b1]
    return min(c, key=lambda x: abs(x - b))


# ====================================================================================== BPM Cameras
def cycles(scene):
    """The song renders in Cycles (the only engine that renders a panoramic camera: the fisheye BPM Cameras)."""
    try:
        return scene.render.engine == 'CYCLES'
    except Exception:
        return False


def bpm_usable(scene, code):
    """A BPM Camera this scene can use: in the catalogue; a fisheye one (MF) only while the song renders in Cycles."""
    return BC.shot(code) is not None and (not BC.is_fisheye(code) or cycles(scene))


def block_beats(scene, b0, b1, G=None):
    """The song's beats for a camera on bars b0..b1 (bpmcams.beats_for): beat times in seconds on the song's clock,
    from its first beat at or after b0 to the beat that closes its last one, and the bar lines among them as plain
    ints counted from its first beat (a tempo map's, 7/8 and 3/4 bars too)."""
    g = transport.grid_cache(scene)
    G = grid(scene) if G is None else G
    t0, t1 = float(G.time_at_bar(float(b0))), float(G.time_at_bar(float(b1)))
    return BC.beats_for(g['bt'], g['downs'], transport.bpb(scene), t0, t1, steady=(G.beat0, G.bpm))


def bpm_plan(scene, it, G=None):
    """(plan, F0, F1) of a BPM Camera: its shot built from the song's beats for its bars (block_beats) round the
    subject's box, at its energy, from its first bar line to its last, plan frame 1 on F0 (its first bar line's
    frame, so every cut lands on the frame nearest its beat; before the song's first frame for a camera that starts
    before the song) and keyed from the song's frames on to F1 (as every camera: _seg_frames); (None, F0, F1) when it
    has no frames in the song."""
    G = grid(scene) if G is None else G
    F0, F1 = _seg_frames(scene, G, it.b0, it.b1)
    if F1 < F0 or not is_bpm(it):
        return None, F0, F1
    times, downs = block_beats(scene, it.b0, it.b1, G)
    if len(times) < 2:
        return None, F0, F1
    fps = transport.fps(scene)
    _base, _heading, size = subject(scene)
    # a camera running past the song's end is planned to its own end bar line all the same (the grid carries on
    # past the last beat) and keyed up to the song's end: the engine needs frames for every beat it is given (v21:
    # planned on the song's frames only, its set-ups past the end had none, and the engine ran away: a cut shot
    # after a tempo change could stop Mixxer), and a hit past its end is then the loop's copy as on any camera.
    # The same at the start (v21): a camera whose first bar falls before the song (the song's first section after a
    # tempo change, x2 or Bar 1 here) is planned from that bar line, its beats before the song too: planned from the
    # song's first frame, a cut shot's first set-ups had no frames and the engine refused it (the camera went)
    P0 = min(F0, transport.frame_at(scene, float(G.time_at_bar(float(it.b0)))))
    P1 = max(F1, transport.frame_at(scene, float(G.time_at_bar(float(it.b1)))) - 1)
    try:
        p = BC.plan(it.bpmcam, times, downs, transport.bpb(scene), size, fps, float(it.energy),
                    (P0 - transport.start_frame(scene)) / fps, P1 - P0 + 1,
                    ctx=ed_ctx(scene, it, G) if BC.is_eduard(it.bpmcam) else None)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer BPM camera %s: %s' % (it.bpmcam, e))
        return None, F0, F1
    return p, P0, F1


def bpm_tempo(scene, it, G=None):
    """The song's tempo under a camera (its first bars' beats, bpm)."""
    G = grid(scene) if G is None else G
    n = max(1, min(4, int(round(float(it.b1) - float(it.b0)))))
    try:
        return float(G.bpm_at(float(it.b0), n))
    except Exception:
        return 120.0


# ====================================================================================== Eduard cameras
_ED_SECS = {}
_ED_CTX = {}


def _song_stamp(scene):
    g = scene.get('mixxer_beats')
    try:
        return (scene.name, float(g.get('stamp', 0.0)) if g is not None else 0.0, scene.get('mixxer_dir', ''))
    except Exception:
        return (scene.name, 0.0, scene.get('mixxer_dir', ''))


def ed_sections(scene, G=None):
    """The song's sections in Eduard's terms (bpmcams.eduard.kind_of: the label, else the pace as Auto Shots reads
    it): [(b0, b1, kind, punch, section, index)]; punch: a drop's first shot is the Drop Punch (a Drop, or a fast part
    straight after a build). Kept until the song, its sections or how they feel change."""
    from . import shots as SH
    from . import songfeel
    spans = [(i, s_, b0, b1) for i, (s_, b0, b1) in enumerate(_section_spans(scene)) if b1 - b0 > EPS]
    measured = songfeel.measured(scene)
    by_feel = songfeel.timing_on(scene) and measured
    key = (_song_stamp(scene), tuple(((s_.get('label') or ''), round(b0, 4), round(b1, 4)) for _i, s_, b0, b1 in
                                     spans), bool(by_feel))
    hit = _ED_SECS.get(key)
    if hit is not None:
        return hit
    G = grid(scene) if G is None else G
    out, prev = [], None
    for i, s_, b0, b1 in spans:
        lab = (s_.get('label') or 'Main').title()
        inten = _part_intensity(scene, b0, b1) if measured else None
        factor = songfeel.feel_at(scene, float(G.time_at_bar(b0)), float(G.time_at_bar(b1))) if by_feel else 1.0
        kind = EDU.kind_of(lab, SH.pace_class(lab, inten, factor))
        out.append((b0, b1, kind, kind == 'drop' and (lab == 'Drop' or prev == 'build'), s_, i))
        prev = kind
    if len(_ED_SECS) > 16:
        _ED_SECS.clear()
    _ED_SECS[key] = out
    return out


def ed_ctx(scene, it, G=None):
    """An Eduard camera's context for its plan (bpmcams.eduard.plan): his kind of the section it starts in, where it
    starts in it (0 to 1), the section's seconds, a bar's seconds there, its seed (its id: the same camera keeps its
    angle when moved) and its direction (+1: Mirror turns it the other way round)."""
    G = grid(scene) if G is None else G
    key = (_song_stamp(scene), int(it.uid), round(float(it.b0), 4), round(float(it.b1), 4))
    c = _ED_CTX.get(key)
    if c is not None:
        return dict(c)
    secs = ed_sections(scene, G)
    b = float(it.b0) + EPS
    hit = next((x for x in secs if x[0] - EPS <= b < x[1]), None) or (secs[-1] if secs and b >= secs[-1][1] else
                                                                       (secs[0] if secs else None))
    if hit is None:
        kind, t0, t1 = 'verse', float(G.time_at_bar(float(it.b0))), float(G.time_at_bar(float(it.b1)))
    else:
        kind, t0, t1 = hit[2], float(G.time_at_bar(hit[0])), float(G.time_at_bar(hit[1]))
    tb = float(G.time_at_bar(float(it.b0)))
    try:
        bar = float(G.bar_seconds(int(math.floor(float(it.b0) + EPS)), 1))
    except Exception:
        bar = 240.0 / max(float(G.bpm_at(float(it.b0), 1)), 1.0)
    c = dict(kind=kind, pos_in=round(min(1.0, max(0.0, (tb - t0) / max(t1 - t0, 1e-6))), 6),
             span=round(max(t1 - t0, 1e-3), 6), bar=round(max(bar, 0.2), 6), seed=int(it.uid), dir=1)
    if len(_ED_CTX) > 2048:
        _ED_CTX.clear()
    _ED_CTX[key] = c
    return dict(c)


def ed_shake_curve(scene, G=None):
    """His shake channel on every song frame (bpmcams.eduard.shake_value): the kicks, the drop's first half bar
    (the drops Auto Shots punches), the bass inside drops. -> (first frame, values)."""
    G = grid(scene) if G is None else G
    sf, fps = transport.start_frame(scene), transport.fps(scene)
    n = max(1, int(scene.frame_end) - sf + 2)
    fr = np.arange(sf, sf + n)
    kick = _channel_raw(scene, 'kick', fr)
    bass = _channel_raw(scene, 'bass', fr)
    t = (fr - sf) / float(fps)
    drop = np.zeros(n)
    hot = np.zeros(n, dtype=bool)
    for b0, b1, kind, punch, _s, _i in ed_sections(scene, G):
        if kind != 'drop':
            continue
        t0, t1 = float(G.time_at_bar(b0)), float(G.time_at_bar(b1))
        hot |= (t >= t0) & (t < t1)
        if punch:
            bar = float(G.bar_seconds(b0, 1))
            m = t >= t0
            drop[m] = np.maximum(drop[m], np.exp(-(t[m] - t0) / (0.5 * bar)))
    v = np.clip(0.55 * kick + 0.9 * drop + 0.2 * bass * hot, 0.0, 1.2)
    return sf, v


def _ed_shake(keys, it, curve):
    """His camera shake on an Eduard camera's keys (each row's orientation times the shake's, on its own axes)."""
    sf, v = curve
    ph = EDU.shake_phases(int(it.uid))
    out = []
    for t, row, const in keys:
        k = int(round(float(t))) - sf
        sv = float(v[min(max(k, 0), len(v) - 1)]) if len(v) else 0.0
        q = EDU.qmul(tuple(float(x) for x in row[3:7]), EDU.shake_quat(*EDU.shake_angles(t, sv, ph)))
        r = np.array(row, dtype=np.float64, copy=True)
        r[3:7] = q
        out.append((t, r, const))
    return out


def bpm_describe(scene, it):
    """What a BPM Camera does here: 'a cut every beat (0.34 s) at 174 bpm'; an Eduard camera: 'Eduard: a drop
    shot, energy 1.6, 2.6 s at 140 bpm'."""
    bpm = bpm_tempo(scene, it)
    if BC.is_eduard(it.bpmcam):
        c = ed_ctx(scene, it)
        G = grid(scene)
        secs = float(G.time_at_bar(float(it.b1))) - float(G.time_at_bar(float(it.b0)))
        return 'Eduard: %s shot, energy %.1f, %.1f s at %d bpm' % (
            {'brk': 'a break', 'intro': 'an intro', 'outro': 'an outro'}.get(c['kind'], 'a ' + c['kind']),
            EDU.section_energy(c['kind'], c['pos_in']) * float(it.energy), secs, round(bpm))
    txt = BC.tempo_text(it.bpmcam, bpm, transport.bpb(scene))
    return '%s at %d bpm' % (txt, round(bpm)) if txt else '%d bpm' % round(bpm)


def _bpm_keys(plan, F0b, Fa, Fb, base, heading, size, mirror, distance, fl, fit=None):
    """A BPM Camera's keys on frames Fa..Fb (inside its own frames from F0b): bpmcams.key_times (every half frame, a
    key a quarter frame after each cut's last old one, that one Constant: no frame shows two set-ups), each the
    plan's camera (bpmcams.view_quat: a level horizon turned by the plan's roll), in the subject's frame at its size:
    into the world through its base and heading (mirror: the other way round; distance: from the aim point). Fit Shots
    to the Look bends it as it does the other shots (its heights into the Look's band, in front of a Look that faces
    one way, under the set), never its timing or its lens. -> ([(time, row, constant)], {whole frame: angle round the
    subject})."""
    kt = BC.key_times(plan.cuts, F0b, Fa, Fb)
    rows = []
    prev_up = None
    for _t, pf, _c in kt:
        pos, look, roll, lens = plan.state(pf)
        q, prev_up = BC.view_quat(look, roll, prev_up)
        rows.append((pos[0], pos[1], pos[2], q[0], q[1], q[2], q[3], lens, 0.0, 0.0, 0.0, 0.0, 0.0))
    local = np.asarray(rows, dtype=np.float64)
    subj = BC.bpm_subject(size)
    world = RT.to_world(local, base, heading, 1.0, mirror=mirror, distance=distance, aim_z=float(subj.T0[2]),
                        floor=fl)
    if fit is not None:
        world = _fit_rows(world, base, size, fit[0], fit[1], ortho=False, heading=heading,
                          reach=fit[2] if len(fit) > 2 else 0.0, sector=fit[3] if len(fit) > 3 else 0.0)
        world[:, 7] = local[:, 7]                   # (the lens stays the plan's: the camera only cuts and moves)
        world[:, 11] = 0.0
        if fl is not None:
            world[:, 2] = np.maximum(world[:, 2], fl)
    loc = local.copy()
    if mirror:
        loc[:, 1] = -loc[:, 1]
    a = RT.azimuth(loc)
    az = {int(t): float(a[j]) for j, (t, _pf, _c) in enumerate(kt) if float(t).is_integer()}
    return [(kt[j][0], world[j], kt[j][2]) for j in range(len(kt))], az


def _fisheye(cam, info=None):
    """The fisheye BPM Cameras' camera: panoramic, Fisheye Equisolid, 14.6 mm on the 36 mm sensor (180 degrees
    corner to corner), a 180 degree field of view. Blender renders it in Cycles only."""
    info = info or {}
    cd = cam.data
    cd.type = 'PANO'
    try:
        cd.panorama_type = 'FISHEYE_EQUISOLID'
        cd.fisheye_lens = float(info.get('lens', 14.6))
        cd.fisheye_fov = math.radians(float(info.get('fov', 180.0)))
    except Exception as e:
        print('Mixxer fisheye camera:', e)
    cd.sensor_fit = 'HORIZONTAL'
    cd.sensor_width = 36.0
    return cam


def make_bpm(scene, uid, code):
    """A camera becomes BPM Camera `code` where it is: its bars, mirror and lights stay (an Empty Camera's own camera
    goes; Drum Cam, its shot and laps make way). -> True when done."""
    code = BC.strip(code)
    st = scene.mixxer_shots
    it = by_uid(scene, uid)[1]
    if it is None or BC.shot(code) is None:
        return False
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if it.empty:
            cam = it.cam
            it.empty = False
            it.cam = None
            _drop_empty_cam(st, cam)
            it = by_uid(scene, uid)[1]
        it.drum = False
        it.shot = ''
        it.lap_auto, it.lap, it.offset, it.beat_lock = False, 1.0, 0, False
        it.bpmcam = code
    finally:
        _GUARD['on'] = _g0
    return True


def bpm_pool(scene, code):
    """The BPM Cameras Shift-click goes through for a camera with `code`: its group's (those this scene can use); an
    Eduard camera's: his moves."""
    if BC.is_eduard(code):
        return EDU.codes()
    grp = BC.group_of(code)
    pool = [s['code'] for s in BC.entries(grp) if bpm_usable(scene, s['code'])]
    return pool or [c for c in BC.codes() if bpm_usable(scene, c)]


def bpm_next(scene, uid, step=1):
    """Shift-click a BPM Camera: the next one of its group, never the one on just before or after it."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return ''
    cur = BC.strip(it.bpmcam)
    pool = bpm_pool(scene, cur)
    if not pool:
        return cur
    avoid = _neighbours(scene, uid)
    k = pool.index(cur) if cur in pool else -1
    for j in range(1, len(pool) + 1):
        c = pool[(k + j * step) % len(pool)]
        if c != cur and c not in avoid:
            return c
    return pool[(k + step) % len(pool)]


def make_shot(scene, uid, code=None):
    """A BPM Camera becomes a Machine Shot (code, or the first that suits it there), its bars kept."""
    it = by_uid(scene, uid)[1]
    if it is None:
        return ''
    code = code if code and shot_info(code) is not None else suggest(scene, it.b0, it.b1)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.bpmcam = ''
        it.shot = code
        it.lap_auto, it.lap = is_music(code), 1.0
        it.beat_lock = is_music(code)
    finally:
        _GUARD['on'] = _g0
    return code


# ====================================================================================== Drum Cam
def scene_fcurve(scene, path):
    """The scene's F-curve on path (its keyframes), or None; nothing is created."""
    ad = scene.animation_data
    if ad is None or ad.action is None:
        return None
    try:
        slot = ad.action_slot
        if slot is None:
            return None
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        cb = action_get_channelbag_for_slot(ad.action, slot)
        return cb.fcurves.find(path) if cb is not None else None
    except Exception:
        try:
            return ad.action.fcurves.find(path)
        except Exception:
            return None


def every_fn(scene):
    """Change Every at a time of the song (seconds): its keyframes, else the setting."""
    st = scene.mixxer_shots
    static = DC.EVERY_NUM.get(st.drum_every, 4)
    fc = scene_fcurve(scene, EVERY_PATH)
    if fc is None or not len(fc.keyframe_points):
        return lambda t: static
    sf, fps = transport.start_frame(scene), transport.fps(scene)

    def at(t):
        return DC.nearest_every(fc.evaluate(sf + float(t) * fps + 0.5))      # (a key on a bar line holds from it)
    return at


def every_keys(scene):
    """Change Every's keyframes: [(frame, number)] (the Camera track draws them)."""
    fc = scene_fcurve(scene, EVERY_PATH)
    if fc is None:
        return []
    return [(float(k.co[0]), DC.nearest_every(k.co[1])) for k in fc.keyframe_points]


def _every_sig(scene):
    fc = scene_fcurve(scene, EVERY_PATH)
    if fc is None:
        return None
    return tuple((round(k.co[0], 3), round(k.co[1], 3)) for k in fc.keyframe_points)


def bar_frame(scene, t=None):
    """The frame of the bar line at or before the playhead (or time t)."""
    t = transport.now_seconds(scene) if t is None else t
    B = math.floor(transport.bar_position(scene, t) + 1e-6)
    return transport.frame_at(scene, transport.time_at_bar(scene, B))


def key_every(scene, value, frame):
    """Key Change Every = value at frame (Constant). The first key also keeps what the song had before it."""
    st = scene.mixxer_shots
    fc = scene_fcurve(scene, EVERY_PATH)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if fc is None or not len(fc.keyframe_points):
            before = st.drum_every
            if int(frame) > scene.frame_start:
                st.drum_every = before
                scene.keyframe_insert(EVERY_PATH, frame=scene.frame_start)
        st.drum_every = value
        scene.keyframe_insert(EVERY_PATH, frame=int(frame))
        fc = scene_fcurve(scene, EVERY_PATH)
        if fc is not None:
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
            fc.update()
    finally:
        _GUARD['on'] = _g0
    _EVERY_SIG[scene.name] = _every_sig(scene)
    apply(scene)


def unkey_every(scene, frame=None):
    """Remove Change Every's key at frame (None: all of them; the setting keeps the value it shows now)."""
    fc = scene_fcurve(scene, EVERY_PATH)
    if fc is None:
        return False
    if frame is None:
        keep = scene.mixxer_shots.drum_every
        ad = scene.animation_data
        try:
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves.remove(fc)
        except Exception:
            try:
                ad.action.fcurves.remove(fc)
            except Exception:
                return False
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            scene.mixxer_shots.drum_every = keep
        finally:
            _GUARD['on'] = _g0
    else:
        ks = [k for k in fc.keyframe_points if abs(k.co[0] - frame) < 0.5]
        if not ks:
            return False
        for k in ks:
            fc.keyframe_points.remove(k)
        fc.update()
    _EVERY_SIG[scene.name] = _every_sig(scene)
    apply(scene)
    return True


def drum_data(scene):
    """The song's drums for Drum Cam: hits of kick, snare, hats, toms, cymbals and the drums level per frame."""
    hits = {}
    for ch in ('kick', 'snare', 'hats', 'toms', 'cymbals'):
        h = bake.channel_hits(scene, ch)
        if h:
            hits[ch] = ([t for t, w in h], [w for t, w in h])
    lt = lv = None
    ob = bpy.data.objects.get('MX_DATA_Chan')
    if ob is not None and ob.type == 'MESH':
        a = ob.data.attributes.get('ch_drums')
        if a is not None and len(a.data):
            lv = np.empty(len(a.data), dtype=np.float32)
            a.data.foreach_get('value', lv)
            lt = np.arange(len(lv), dtype=np.float64) / transport.fps(scene)
    return DC.Drums(hits, lt, lv)


def drum_plan(scene):
    """Drum Cam's cuts for the song as it is: [dict(start, end, index, preset, kind, bar, code, mirror, ...)]; a
    cut's index is its camera block's uid. Each Drum Cam camera's cuts cover all of it (keyed where it is on)."""
    st = scene.mixxer_shots
    G = grid(scene)
    rank = _rank(scene)
    rows = []
    for it in st.blocks:
        r = rank.get(it.line)
        if not it.drum or r is None or r[1]:              # (muted lines are left out)
            continue
        a, e = max(0.0, float(G.time_at_bar(float(it.b0)))), float(G.time_at_bar(float(it.b1)))
        if e - a > 1e-3:
            rows.append(dict(start=a, end=e, preset=it.drum_preset, index=it.uid))
    if not rows:
        return []
    D = drum_data(scene)
    clips = DC.place(rows, grid(scene), D, every_fn(scene), q=transport.bpb(scene))
    size = subject(scene)[2]
    return DC.choose(clips, D, have=lambda c: shot_info(c) is not None and
                     sampler.key_of(c, sampler.norm(c, size)[0]) not in sampler.FAILED)


def drum_clips(scene):
    """The Drum Cam cuts the last apply keyed (the Camera track draws them)."""
    try:
        return json.loads(scene.get('mx_drum_clips', '[]') or '[]')
    except Exception:
        return []


@bpy.app.handlers.persistent
def _on_depsgraph(scene, depsgraph=None):
    """Change Every's keys moved in the Dope Sheet or Graph Editor (or a key added from its keyframe button): the
    Drum Cam is cut again a moment later."""
    try:
        if not hasattr(scene, 'mixxer_shots') or not any(it.drum for it in scene.mixxer_shots.blocks):
            return
        sig = _every_sig(scene)
        if _EVERY_SIG.get(scene.name, 'unset') == 'unset':
            _EVERY_SIG[scene.name] = sig
            return
        if sig == _EVERY_SIG.get(scene.name):
            return
        _EVERY_SIG[scene.name] = sig
        name = scene.name

        def later():
            sc = bpy.data.scenes.get(name)
            if sc is not None:
                try:
                    apply(sc)
                except Exception as e:
                    print('Mixxer Drum Cam after a key change:', e)
            return None
        if bpy.app.timers.is_registered(later):
            return
        bpy.app.timers.register(later, first_interval=0.4)
    except Exception:
        pass


# ====================================================================================== apply
def _floor():
    return FLOOR_Z + 0.12 if bpy.data.objects.get('MX_CamCtrl') is not None else None


def is_ours_cam(o):
    """A camera the section cameras switch to: the shot cameras, an Empty Camera."""
    return o is not None and (o.name in (CAM, CAM_FLAT, CAM_FISH) or bool(o.get(EMPTY_TAG)))


def _base_camera(scene):
    """The camera the song has without section cameras: Mixxer's orbit rig, else the scene's own camera from
    before."""
    o = bpy.data.objects.get('CAM_Mixxer')
    if o is not None:
        return o
    o = bpy.data.objects.get(scene.get('mx_shot_base', '') or '')
    if o is not None and o.type == 'CAMERA' and not is_ours_cam(o):
        return o
    c = scene.camera
    return c if c is not None and not is_ours_cam(c) else None


def _camera(scene, name, ortho):
    o = bpy.data.objects.get(name)
    if o is None:
        cd = bpy.data.cameras.new(name)
        o = bpy.data.objects.new(name, cd)
        r0 = bpy.data.objects.get('CAM_Mixxer')
        coll = r0.users_collection[0] if r0 is not None and r0.users_collection else scene.collection
        coll.objects.link(o)
        o['mixxer'] = 1
    cd = o.data
    cd.type = 'ORTHO' if ortho else 'PERSP'
    cd.sensor_fit = 'HORIZONTAL'
    cd.sensor_width = 36.0
    cd.clip_start = 0.05
    o.rotation_mode = 'QUATERNION'
    o.hide_select = True
    return o


def _remove(name):
    o = bpy.data.objects.get(name)
    if o is None:
        return
    data = o.data
    acts = [o.animation_data.action if o.animation_data else None,
            data.animation_data.action if data is not None and data.animation_data else None]
    bpy.data.objects.remove(o)
    if data is not None and data.users == 0:
        bpy.data.cameras.remove(data)
    for a in acts:
        if a is not None and a.users == 0:
            bpy.data.actions.remove(a)


def _fcurve_keys(idb, path, cols, times, const):
    """Fresh F-curves on idb.path (one per column of cols) with keys at times; const marks Constant keys."""
    fcs = bake._fcurves(idb)
    t = np.asarray(times, dtype=np.float32)
    interp = np.where(np.asarray(const, dtype=bool), 0, 1).astype(np.int32)    # CONSTANT, LINEAR
    cols = np.asarray(cols, dtype=np.float32)
    if cols.ndim == 1:
        cols = cols[:, None]
    for i in range(cols.shape[1]):
        fc = fcs.find(path, index=i)
        if fc is not None:
            fcs.remove(fc)
        fc = fcs.new(path, index=i)
        fc.keyframe_points.add(len(t))
        co = np.empty(2 * len(t), np.float32)
        co[0::2] = t
        co[1::2] = cols[:, i]
        fc.keyframe_points.foreach_set('co', co)
        fc.keyframe_points.foreach_set('interpolation', interp)
        fc.update()


def _key_camera(cam, keys, any_dof):
    keys = sorted(keys, key=lambda k: k[0])
    t = [k[0] for k in keys]
    rows = np.asarray([k[1] for k in keys])
    const = [k[2] for k in keys]
    _fcurve_keys(cam, 'location', rows[:, 0:3], t, const)
    _fcurve_keys(cam, 'rotation_quaternion', RT.continuous(rows[:, 3:7]), t, const)
    cd = cam.data
    if cd.type == 'ORTHO':
        _fcurve_keys(cd, 'ortho_scale', rows[:, 8], t, const)
    else:
        _fcurve_keys(cd, 'lens', rows[:, 7], t, const)
    for j, p in ((9, 'shift_x'), (10, 'shift_y')):
        fcs = bake._fcurves(cd)
        if np.any(np.abs(rows[:, j]) > 1e-5):
            _fcurve_keys(cd, p, rows[:, j], t, const)
        else:
            fc = fcs.find(p, index=0)
            if fc is not None:
                fcs.remove(fc)
            setattr(cd, p, 0.0)
    cd.dof.use_dof = bool(any_dof)
    if any_dof:
        fd = np.where(rows[:, 11] > 0, rows[:, 11], 1.0)
        fs = np.where(rows[:, 11] > 0, np.maximum(rows[:, 12], 0.1), 128.0)
        _fcurve_keys(cd, 'dof.focus_distance', fd, t, const)
        _fcurve_keys(cd, 'dof.aperture_fstop', fs, t, const)
    dist = np.linalg.norm(rows[:, 0:3], axis=1)
    cd.clip_end = float(min(5000.0, max(600.0, 3.0 * float(dist.max()) if len(dist) else 600.0)))


def _ortho_in(rows, base, size, heading):
    """An orthographic camera slid along its view to a few subject sizes from it: the same picture (no
    perspective), but inside the stage's fog and clip range, like the other shots."""
    from mathutils import Quaternion
    r = np.array(rows, dtype=np.float64, copy=True)
    c = np.array([base[0], base[1], base[2] + 0.45 * size[2]])
    D = 2.5 * math.sqrt(sum(v * v for v in size))
    for i in range(len(r)):
        q = Quaternion(r[i, 3:7])
        fwd = np.array(q @ Vector((0.0, 0.0, -1.0)))
        d = float(np.dot(c - r[i, 0:3], fwd))
        if d > D:
            r[i, 0:3] += (d - D) * fwd
    return r


# ====================================================================================== fly-through Looks (v32)
# A tunnel is flown through, not looked at: round its box the shots would see it from outside or from inside a wall.
# In one, every camera is moved onto the tunnel camera's axis and its move translated, key for key - so its cuts
# and the moves that land on the beat stay where they were (Machine Shots, Drum Cam, BPM Cameras alike).
FLY_ROLL = 0.5     # a shot's turn round the subject -> the camera's roll round the axis (a whole lap: half a roll)
FLY_PITCH = 0.18   # its height above the subject -> looking a little down
FLY_YAW = 0.6      # its framing off the subject's centre -> looking a little to that side
FLY_LIFT = 0.35    # metres the camera rides higher for a shot from straight above


FLY_LOOKS = {'ASCII_TUNNEL', 'RAZOR', 'HOLO_TERRAIN'}   # flown or looked into from the front (camera mode 1)


def fly_home(scene):
    """Where Mixxer's own camera flies a fly-through Look from - the tunnel camera (mode 3: on the axis, looking down
    +Y), or for a tunnel or a land looked into from the front (FLY_LOOKS, mode 1) the front camera: {'pos', 'pitch'
    (radians, looking down when negative), 'lens'}; None for a Look that is looked at."""
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        return None
    try:
        mode = int(round(float(ctrl.get('mode', 0))))
        R, t = float(ctrl.get('radius', 10.0)), float(ctrl.get('target_z', 0.4))
        L = float(ctrl.get('lens', 18.0))
        if mode == 3:
            return {'pos': (0.0, -0.15 * R, t), 'pitch': 0.0, 'lens': L}
        if mode == 1 and scene.get('mx_look', '') in FLY_LOOKS:
            h = float(ctrl.get('height', 1.2))
            return {'pos': (0.0, -R, h), 'pitch': math.atan2(t - h, R), 'lens': L}
    except Exception:
        return None
    return None


def fly_axis(scene):
    """fly_home when the section cameras go inside: Fit Shots to the Look and Fly-Through Inside on, the subject the
    visualizers; else None."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None or not st.fit_look or not st.fly_inside or st.subject != 'VIZ':
        return None
    return fly_home(scene)


def _qrot(q, v):
    """Vectors v (n x 3) turned by quaternions q (n x 4, w x y z)."""
    w, u = q[:, 0:1], q[:, 1:4]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def fly_rows(rows, base, heading, size, ax, ortho=False):
    """Camera rows round the subject's box (world: location, rotation, lens ...) -> the same moment inside the
    tunnel: on its axis (ax: fly_axis), looking down it, rolled by the shot's angle round the subject (unwrapped: an
    orbit is a steady roll) plus the shot's own dutch angle, looking a little down and riding a little higher for a
    shot from above, turned a little to the side it framed off-centre, its lens the Look's widened or narrowed by the
    shot's lens and closeness (a close or long shot: a longer lens). Timing untouched: one row in, one row out."""
    r = np.array(rows, dtype=np.float64, copy=True)
    n = len(r)
    if not n:
        return r
    c = np.array([base[0], base[1], base[2] + 0.45 * size[2]])
    d = r[:, 0:3] - c
    ch, sh = math.cos(heading), math.sin(heading)
    lx = ch * d[:, 0] + sh * d[:, 1]                       # (in the subject's frame: its front +X)
    ly = -sh * d[:, 0] + ch * d[:, 1]
    lz = d[:, 2]
    hor = np.hypot(lx, ly)
    az = np.unwrap(np.arctan2(ly, lx))
    el = np.arctan2(lz, np.maximum(hor, 1e-6))
    diag = max(1e-3, math.sqrt(sum(float(v) * float(v) for v in size)))
    dn = np.maximum(np.sqrt(hor * hor + lz * lz) / diag, 0.05)
    q = r[:, 3:7] / np.maximum(np.linalg.norm(r[:, 3:7], axis=1, keepdims=True), 1e-9)
    fwd = _qrot(q, np.tile([0.0, 0.0, -1.0], (n, 1)))
    up = _qrot(q, np.tile([0.0, 1.0, 0.0], (n, 1)))
    yaw_off = np.arctan2(fwd[:, 1], fwd[:, 0]) - np.arctan2(-d[:, 1], -d[:, 0])
    yaw_off = (yaw_off + math.pi) % (2.0 * math.pi) - math.pi
    lvl = np.tile([0.0, 0.0, 1.0], (n, 1)) - fwd * fwd[:, 2:3]
    ln = np.linalg.norm(lvl, axis=1, keepdims=True)
    lvl = np.where(ln > 0.2, lvl / np.maximum(ln, 1e-9), up)
    own = np.arctan2(np.sum(np.cross(lvl, up) * fwd, axis=1), np.sum(lvl * up, axis=1))
    roll = az * FLY_ROLL + own
    pitch = np.clip(-el * FLY_PITCH, -0.2, 0.2)
    yaw = np.clip(yaw_off * FLY_YAW, -0.26, 0.26)
    L = np.full(n, 35.0) if ortho else np.clip(r[:, 7], 8.0, 300.0)
    lens = float(ax['lens']) * np.clip(np.sqrt(L / 35.0) * np.power(1.6 / dn, 0.3), 0.7, 2.0)
    out = np.zeros_like(r)
    px, py, pz = ax['pos']
    out[:, 0], out[:, 1] = px, py
    out[:, 2] = pz + np.sin(el) * FLY_LIFT
    from mathutils import Euler, Quaternion
    for i in range(n):
        qq = Euler((math.pi / 2.0 + float(ax.get('pitch', 0.0)) + float(pitch[i]), 0.0, float(yaw[i])),
                   'XYZ').to_quaternion() @ \
            Quaternion((0.0, 0.0, 1.0), float(roll[i]))
        out[i, 3:7] = (qq.w, qq.x, qq.y, qq.z)
    out[:, 7] = lens
    return out


def _fly_keys(ks, base, heading, size, ax, ortho=False):
    """[(time, row, constant)] round the box -> inside the tunnel (fly_rows), the same times and cuts."""
    if not ks:
        return ks
    rows = fly_rows(np.asarray([k[1] for k in ks]), base, heading, size, ax, ortho=ortho)
    return [(k[0], rows[j], k[2]) for j, k in enumerate(ks)]


def _keys_for(scene, G, shot, F0, F1, B0, N, offset, base, heading, back, mirror, distance, fl, size, fit=None,
              beats=False):
    """One shot on frames F0..F1 (a section or a Drum Cam cut): its keys in the world and its angle round the
    subject on whole frames. fit: ((lowest, highest) degrees, headroom z) to fit the shot to the Look, or None.
    beats: the shot's time counted in the song's beats (a music shot on the beat), not in bars."""
    sec = RT.Section(shot, F0, F1, B0, N, offset=float(offset), beats=beats)
    ks, segs = RT.section_keys(G, sec)
    local = np.asarray([k[1] for k in ks])
    world = RT.to_world(local, base, heading, back, mirror=mirror, distance=distance, aim_z=0.45 * shot.size[2],
                        floor=fl)
    if shot.ortho:
        world = _ortho_in(world, base, size, heading)
    if fit is not None:
        world = _fit_rows(world, base, size, fit[0], fit[1], ortho=shot.ortho, heading=heading,
                          reach=fit[2] if len(fit) > 2 else 0.0, sector=fit[3] if len(fit) > 3 else 0.0)
        if fl is not None:
            world[:, 2] = np.maximum(world[:, 2], fl)
    loc = local.copy()
    if mirror:
        loc[:, 1] = -loc[:, 1]
    a = RT.azimuth(loc)
    az = {int(k[0]): float(a[j]) for j, k in enumerate(ks) if float(k[0]).is_integer()}
    return [(k[0], world[j], k[2]) for j, k in enumerate(ks)], az


def _seg_frames(scene, G, a, e):
    """The song frames F0..F1 (inclusive) of bars a..e."""
    F0 = max(transport.start_frame(scene), transport.frame_at(scene, float(G.time_at_bar(float(a)))))
    F1 = min(transport.frame_at(scene, float(G.time_at_bar(float(e)))) - 1, scene.frame_end)
    return F0, F1


def apply(scene, wait=False):
    """Key the section cameras (and the beat lights) for the song as it is now: each camera where it is on (the
    program: resolve). Shots not recorded yet for this subject are recorded in the background first (wait: right
    here, for tests and command-line renders)."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None:
        return 0
    if not scene.get('mixxer_song') or scene.get('mx_live'):
        clear(scene, keep_settings=True)
        return 0
    sync(scene)
    _fit_migrate(scene)
    prog = resolve(scene)
    vis = {}
    for a, e, u in prog:
        vis.setdefault(u, []).append((a, e))
    items = {it.uid: it for it in st.blocks}
    want = [(items[u], segs) for u, segs in vis.items() if u in items and items[u].shot and not items[u].drum and
            not items[u].empty and not items[u].bpmcam and shot_info(items[u].shot) is not None]
    bpms = [(items[u], segs) for u, segs in vis.items() if u in items and is_bpm(items[u])]
    empties = [(items[u], segs) for u, segs in vis.items() if u in items and items[u].empty]
    clips = drum_plan(scene) if any(it.drum for it in st.blocks) else []
    scene['mx_drum_clips'] = json.dumps(clips)
    if not want and not clips and not empties and not bpms:
        _remove(CAM)
        _remove(CAM_FLAT)
        _remove(CAM_FISH)
        markers(scene, [])
        scene['mx_shot_runs'] = '[]'
        _motion_blur(scene, False)
        apply_lights(scene, {}, prog)
        STATUS.update(text='', t=time.time())
        _touch(scene)
        _LAST_AZ[scene.name] = {}
        _lights_follow(scene)
        return 0
    base, heading, size = subject(scene)
    missing = sampler.request(scene, [it.shot for it, _s in want] + [c['code'] for c in clips], size,
                              on_done=lambda sc: apply(sc), wait=wait) if (want or clips) else []
    G = grid(scene)
    fl = _floor()
    fit = None
    if st.fit_look:
        if st.box_head < 0.0 or st.box_reach <= 0.0:   # (a scene from before: measured once)
            _g0 = _GUARD['on']
            _GUARD['on'] = True
            try:
                st.box_head = headroom(scene, base, heading, size)
                st.box_reach = _rig_reach(base, size)
            finally:
                _GUARD['on'] = _g0
        fit = (look_band(scene, size) if st.subject == 'VIZ' else (-90.0, 90.0), max(0.0, float(st.box_head)),
               float(st.box_reach), look_sector(scene) if st.subject == 'VIZ' else 0.0)
    fly = fly_axis(scene)                           # (v32: a fly-through Look - every camera inside, on its axis)
    if fly is not None:
        fit = None
    keys = {CAM: [], CAM_FLAT: [], CAM_FISH: []}
    dof = {CAM: False, CAM_FLAT: False, CAM_FISH: False}
    runs, az = [], {}
    fish = None
    shake = None
    for it, segs in bpms:                         # BPM Cameras: built from the song's beats under them
        p, F0b, F1b = bpm_plan(scene, it, G)
        if p is None:
            continue
        cam_info = (p.info or {}).get('camera')
        name = CAM_FISH if cam_info else CAM
        if cam_info:
            fish = cam_info
        for a, e in segs:
            F0, F1 = _seg_frames(scene, G, a, e)
            F0, F1 = max(F0, F0b), min(F1, F1b)
            if F1 < F0:
                continue
            ks, a_ = _bpm_keys(p, F0b, F0, F1, base, heading, size, it.mirror, st.distance, fl,
                               None if cam_info else fit)
            if fly is not None:
                ks = _fly_keys(ks, base, heading, size, fly)
            if BC.is_eduard(it.bpmcam):               # (his camera shake: on kicks and drops)
                if shake is None:
                    shake = ed_shake_curve(scene, G)
                ks = _ed_shake(ks, it, shake)
            keys[name] += ks
            az.update(a_)
            runs.append((F0, F1, name, it.bpmcam, 0))
    for it, segs in want:
        data, back = sampler.recorded(scene, it.shot, size)
        if data is None:
            continue
        s_info = shot_info(it.shot) or {}
        shot = RT.Shot(data, bpm=s_info.get('bpm'))
        _F0, _F1, B0, N, bar_s = plan(scene, it, G, shot)
        name = CAM_FLAT if shot.ortho and fly is None else CAM
        for a, e in segs:
            F0, F1 = _seg_frames(scene, G, a, e)
            if F1 < F0:
                continue
            ks, a_ = _keys_for(scene, G, shot, F0, F1, B0, N, it.offset, base, heading, back, it.mirror, st.distance,
                               fl, size, fit, beats=it.beat_lock)
            if fly is not None:
                ks = _fly_keys(ks, base, heading, size, fly, ortho=shot.ortho)
            keys[name] += ks
            az.update(a_)
            dof[name] = dof[name] or (shot.dof and fly is None)
            runs.append((F0, F1, name, it.shot, 0))
    for c in clips:
        segs = vis.get(c.get('index'), [])
        if not segs:
            continue
        data, back = sampler.recorded(scene, c['code'], size)
        if data is None:
            continue
        shot = RT.Shot(data, bpm=(shot_info(c['code']) or {}).get('bpm'))
        B0 = float(G.bars(c['start']))
        bar_s = G.bar_seconds(int(round(B0)), 4)
        N = DC.lap_bars(shot.native_seconds(), float(G.bars(c['end'])) - B0, bar_s, fit=st.drum_fit)
        c['lap'] = N
        name = CAM_FLAT if shot.ortho and fly is None else CAM
        for a, e in segs:                                 # (a cut under another camera is keyed where it shows)
            s0 = max(float(c['start']), float(G.time_at_bar(float(a))))
            s1 = min(float(c['end']), float(G.time_at_bar(float(e))))
            if s1 - s0 <= 1e-4:
                continue
            F0 = max(scene.frame_start, transport.frame_at(scene, s0))
            F1 = min(transport.frame_at(scene, s1) - 1, scene.frame_end)
            if F1 < F0:
                continue
            ks, a_ = _keys_for(scene, G, shot, F0, F1, B0, N, 0.0, base, heading, back, c['mirror'], st.distance,
                               fl, size, fit)
            if fly is not None:
                ks = _fly_keys(ks, base, heading, size, fly, ortho=shot.ortho)
            keys[name] += ks
            az.update(a_)
            dof[name] = dof[name] or (shot.dof and fly is None)
            runs.append((F0, F1, name, c['code'], 1))
    n_moving = len(runs)
    for it, segs in empties:
        cam = empty_cam(scene, it)
        for a, e in segs:
            F0, F1 = _seg_frames(scene, G, a, e)
            if F1 >= F0:
                runs.append((F0, F1, cam.name, cam.name, 0))
    scene['mx_drum_clips'] = json.dumps(clips)
    for name in (CAM, CAM_FLAT, CAM_FISH):
        if keys[name]:
            cam = _camera(scene, name, name == CAM_FLAT)
            if name == CAM_FISH:
                _fisheye(cam, fish)
            _key_camera(cam, keys[name], dof[name])
        else:
            _remove(name)
    runs.sort(key=lambda r: (r[0], r[1]))
    markers(scene, runs)
    scene['mx_shot_runs'] = json.dumps(runs)
    _motion_blur(scene, bool(n_moving) and st.motion_blur)
    apply_lights(scene, az, prog)
    _LAST_AZ[scene.name] = dict(az)
    n_miss = len(missing)
    STATUS.update(text=('Recording %d shot%s for this subject...' % (n_miss, '' if n_miss == 1 else 's'))
                  if n_miss else '', t=time.time())
    try:
        scene.frame_set(scene.frame_current)
    except Exception:
        pass
    _EVERY_SIG[scene.name] = _every_sig(scene)
    _touch(scene)
    _lights_follow(scene)
    return len(runs)


def _touch(scene):
    """The camera changed: the Studio's camera previews are made again."""
    try:
        from . import camstrip
        camstrip.touch(scene, 'section cameras')
    except Exception:
        pass


def clear(scene, keep_settings=False):
    """Section cameras off: cameras, markers, lights and motion blur back as they were (the settings stay unless
    keep_settings is False)."""
    _remove(CAM)
    _remove(CAM_FLAT)
    _remove(CAM_FISH)
    markers(scene, [])
    scene['mx_shot_runs'] = '[]'
    scene['mx_drum_clips'] = '[]'
    _motion_blur(scene, False)
    remove_lights()
    if not keep_settings and hasattr(scene, 'mixxer_shots'):
        st = scene.mixxer_shots
        cams = {it.cam for it in st.blocks if it.empty and it.cam is not None}
        _g0 = _GUARD['on']
        _GUARD['on'] = True
        try:
            st.blocks.clear()
            st.lines.clear()
            st.groups.clear()
            st.blocks_v = 1
            st.lines_v = 1
            for cam in cams:
                _drop_empty_cam(st, cam)
        finally:
            _GUARD['on'] = _g0
        set_selection(scene, [], -1)
        set_line_selection(scene, [])
    _touch(scene)
    _LAST_AZ[scene.name] = {}
    _lights_follow(scene)


# ====================================================================================== markers
def _ours(scene):
    try:
        return [tuple(x) for x in json.loads(scene.get(MARK, '[]') or '[]')]
    except Exception:
        return []


def _restore_taken(scene):
    try:
        saved = json.loads(scene.get(SAVED, '{}') or '{}')
    except Exception:
        saved = {}
    for m in scene.timeline_markers:
        cam = bpy.data.objects.get(saved.get('%s@%d' % (m.name, m.frame), '') or '')
        if cam is not None:
            m.camera = cam
    scene[SAVED] = '{}'


def _clear_markers(scene):
    ours = set(_ours(scene))
    for m in [m for m in scene.timeline_markers if (m.name, m.frame) in ours]:
        scene.timeline_markers.remove(m)
    scene[MARK] = '[]'
    _restore_taken(scene)


def camera_at(scene, f):
    """The camera a frame renders with: the latest camera marker at or before it, else the scene's camera."""
    best = None
    for m in scene.timeline_markers:
        if m.camera is not None and m.frame <= f and (best is None or m.frame >= best.frame):
            best = m
    return best.camera if best is not None else scene.camera


def markers(scene, runs):
    """Timeline markers: to the shot camera where its sections start, back to the song's own camera after them;
    any other camera marker inside a shot section (your own) points at the shot camera
    while the section has its shot, and gets its camera back afterwards."""
    _clear_markers(scene)
    base = _base_camera(scene)
    if base is not None and not is_ours_cam(base) and not scene.get('mx_shot_base'):
        scene['mx_shot_base'] = base.name
    if not runs:
        if scene.camera is None or is_ours_cam(scene.camera):
            c = camera_at(scene, scene.frame_current) if any(m.camera for m in scene.timeline_markers) else base
            if c is not None and not is_ours_cam(c):
                scene.camera = c
            elif base is not None:
                scene.camera = base
        if 'mx_shot_base' in scene.keys():
            del scene['mx_shot_base']
        return
    runs = _merged(runs)
    foreign = [(m.frame, m.camera) for m in scene.timeline_markers if m.camera is not None]

    def base_at(f):
        best = None
        for fr, cam in foreign:
            if fr <= f and (best is None or fr >= best[0]):
                best = (fr, cam)
        return best[1] if best is not None else base
    ours = []
    # before the first camera: the song's own camera (Blender takes the left-most marker's camera for the frames
    # before every marker, which would be the shot camera standing still)
    if runs[0][0] > scene.frame_start and not any(fr <= runs[0][0] for fr, _c in foreign):
        if base is not None and not is_ours_cam(base):
            m = scene.timeline_markers.new('◁ Orbit', frame=int(scene.frame_start))
            m.camera = base
            ours.append((m.name, m.frame))
    for k, (F0, F1, name, code) in enumerate(runs):
        cam = bpy.data.objects.get(name)
        if cam is None:
            continue
        m = scene.timeline_markers.new('▶ %s' % code, frame=int(F0))
        m.camera = cam
        ours.append((m.name, m.frame))
        nxt = runs[k + 1][0] if k + 1 < len(runs) else None
        fe = int(F1) + 1
        if fe <= scene.frame_end and nxt != fe:
            back = base_at(fe)
            if back is not None:
                m = scene.timeline_markers.new('◁ Orbit', frame=fe)
                m.camera = back
                ours.append((m.name, m.frame))
    scene[MARK] = json.dumps(ours)
    # other camera markers inside the shot sections follow the shot camera while it is on
    oset = set(ours)
    saved = {}
    for m in scene.timeline_markers:
        if m.camera is None or (m.name, m.frame) in oset:
            continue
        for F0, F1, name, code in runs:
            if F0 <= m.frame <= F1 and m.camera.name != name:
                saved['%s@%d' % (m.name, m.frame)] = m.camera.name
                m.camera = bpy.data.objects.get(name)
                break
    scene[SAVED] = json.dumps(saved)
    c = camera_at(scene, scene.frame_current)
    if c is not None:
        scene.camera = c


def _merged(runs):
    """Runs (F0, F1, camera, code[, drum]) in order; Drum Cam cuts that follow each other on the same camera are one
    run (one marker: the cuts are keys, not markers)."""
    out = []
    for r in sorted(tuple(r) + (0,) * (5 - len(r)) for r in runs):
        F0, F1, name, code, drum = r[:5]
        if out and drum and out[-1][4] and out[-1][2] == name and F0 <= out[-1][1] + 1:
            p = out[-1]
            out[-1] = (p[0], max(p[1], F1), name, 'Drum Cam', 1)
            continue
        out.append((F0, F1, name, 'Drum Cam' if drum else code, drum))
    return [r[:4] for r in out]


def refresh_markers(scene):
    """After other camera markers changed (an older file's cameras put back): the shot sections' markers go back on
    top."""
    try:
        runs = [tuple(r) for r in json.loads(scene.get('mx_shot_runs', '[]') or '[]')]
    except Exception:
        runs = []
    if runs and all(bpy.data.objects.get(r[2]) is not None for r in runs):
        markers(scene, runs)


def is_ours(scene, m):
    """A timeline marker the section cameras made."""
    return (m.name, m.frame) in set(_ours(scene))


# ====================================================================================== motion blur
def _motion_blur(scene, on):
    r = scene.render
    raw = scene.get(MB_SAVED)
    if on:
        if not raw:
            scene[MB_SAVED] = json.dumps(dict(use=bool(r.use_motion_blur), shutter=float(r.motion_blur_shutter),
                                              pos=r.motion_blur_position,
                                              steps=int(getattr(scene.eevee, 'motion_blur_steps', 1))))
        r.use_motion_blur = True
        r.motion_blur_shutter = 0.5           # the Machine Shots' shutter
        r.motion_blur_position = 'CENTER'     # (the keys around a cut keep Center and Start clean)
    elif raw:
        try:
            d = json.loads(raw)
            r.use_motion_blur = bool(d.get('use', False))
            r.motion_blur_shutter = float(d.get('shutter', 0.5))
            r.motion_blur_position = d.get('pos', 'CENTER')
        except Exception as e:
            print('Mixxer motion blur restore:', e)
        del scene[MB_SAVED]


# ====================================================================================== beat lights
def _light_objects():
    c = bpy.data.collections.get(LIGHTS)
    return list(c.objects) if c is not None else []


def _drop_lights(prefix=''):
    for o in [o for o in _light_objects() if o.name.startswith(prefix)]:
        data = o.data
        acts = [o.animation_data.action if o.animation_data else None,
                data.animation_data.action if data is not None and data.animation_data else None]
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            bpy.data.lights.remove(data)
        for a in acts:
            if a is not None and a.users == 0:
                bpy.data.actions.remove(a)


def remove_lights():
    _drop_lights()
    c = bpy.data.collections.get(LIGHTS)
    if c is not None and not c.objects:
        bpy.data.collections.remove(c)


def _lights_coll(scene):
    c = bpy.data.collections.get(LIGHTS)
    if c is None:
        c = bpy.data.collections.new(LIGHTS)
        stage = bpy.data.collections.get('MX_Stage')
        (stage.children if stage is not None and stage.name in {x.name for x in scene.collection.children_recursive}
         else scene.collection.children).link(c)
        c['mixxer'] = 1
    return c


def _aim(o, pos, aim, along=None):
    z = (pos - aim)
    z = z.normalized() if z.length > 1e-6 else Vector((0.0, 0.0, 1.0))
    if along is None:
        o.rotation_euler = (-z).to_track_quat('-Z', 'Y').to_euler()
        return
    x = along - z * along.dot(z)
    if x.length < 1e-4:
        x = Vector((0.0, 1.0, 0.0)) - z * z.y
    x.normalize()
    y = z.cross(x)
    o.rotation_euler = Matrix((x, y, z)).transposed().to_euler()


def _shadow_limit(ld, size):
    """A beat light's smallest shadow pixel: the Lights track's (lights.layout.shadow_limit, 10 cm round a machine-sized
    subject). At Blender's 1 mm a whole ring lit at once ran EEVEE's shadow pool out at 1920 x 1080 and those frames
    rendered about a third too dark; at 10 cm it fits, and a render looks the same as at 1 mm with a pool big enough."""
    try:
        from .lights import layout as LY
        lim = LY.shadow_limit(size)
        if abs(ld.shadow_maximum_resolution - lim) > 1e-6:
            ld.shadow_maximum_resolution = lim
    except Exception:
        pass


def _beat_light_shadows(scene):
    """A file from before: its beat lights get their shadow pixels when it opens (only if they differ)."""
    objs = [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.startswith(('L_Beat_Ring_', 'L_Beat_Tube_'))]
    if objs:
        size = subject(scene)[2]
        for o in objs:
            _shadow_limit(o.data, size)


def _rig(scene, kind, base, heading, size):
    """The hidden ring or tubes for this subject (made or moved): [(light object, local angle)], layout."""
    lay = BL.ring_layout(size) if kind == 'RING' else BL.tube_layout(size)
    c = _lights_coll(scene)
    R = Matrix.Rotation(heading, 3, 'Z')
    F = R @ Vector((1.0, 0.0, 0.0))
    out = []
    for i, (p, q) in enumerate(zip(lay['pos'], lay['aim'])):
        name = 'L_Beat_%s_%02d' % ('Ring' if kind == 'RING' else 'Tube', i)
        o = bpy.data.objects.get(name)
        if o is None or o.type != 'LIGHT':
            ld = bpy.data.lights.new(name, 'AREA')
            o = bpy.data.objects.new(name, ld)
            c.objects.link(o)
            o['mixxer'] = 1
        ld = o.data
        ld.shape = 'RECTANGLE'
        ld.size, ld.size_y = lay['size']
        ld.volume_factor = 0.12             # hidden lights: they light the subject, not the fog in front of the lens
        ld.specular_factor = 0.5            # soft streaks in the paint, no bright panels in a wet floor
        try:
            ld.use_soft_falloff = True
        except Exception:
            pass
        _shadow_limit(ld, size)
        pos = Vector(base) + R @ Vector(p)
        aim = Vector(base) + R @ Vector(q)
        o.location = pos
        _aim(o, pos, aim, along=F if kind == 'TUBE' else None)
        o['mx_E'] = float(lay['E'])
        o.hide_select = True
        out.append(o)
    # a smaller subject: the extra lights of a bigger rig go
    pre = 'L_Beat_%s_' % ('Ring' if kind == 'RING' else 'Tube')
    keep = set(out)
    for o in [o for o in list(c.objects) if o.name.startswith(pre) and o not in keep]:
        d = o.data
        bpy.data.objects.remove(o)
        if d is not None and d.users == 0:
            bpy.data.lights.remove(d)
    return out, lay


def _follow_channel(scene):
    """The channel Light Power follows, if the song has it (else 'NONE')."""
    st = getattr(scene, 'mixxer_shots', None)
    ch = st.lights_follow if st is not None else 'NONE'
    ac = bpy.data.objects.get('AUDIO_CTRL')
    return ch if ch != 'NONE' and ac is not None and ch in ac.keys() else 'NONE'


def _driver(o, scene):
    """energy = level x the rig's full power x Light Power (x the followed channel, when it follows one): a simple
    expression, so nothing runs at render time."""
    ld = o.data
    try:
        ld.driver_remove('energy')
    except Exception:
        pass
    fc = ld.driver_add('energy')
    d = fc.driver
    d.type = 'SCRIPTED'
    vs = [('lev', 'OBJECT', o, '["mx_lev"]'), ('E', 'OBJECT', o, '["mx_E"]'),
          ('g', 'SCENE', scene, '["mx_beat_lights_power"]')]
    expr = 'lev*E*g'
    ch = _follow_channel(scene)
    if ch != 'NONE':
        ac = bpy.data.objects['AUDIO_CTRL']
        if 'mx_beat_lights_follow' not in scene.keys():
            _power(scene)
        vs += [('a', 'SCENE', scene, '["mx_beat_lights_follow"]'), ('c', 'OBJECT', ac, '["%s"]' % ch)]
        if ch + '_gain' in ac.keys():
            vs.append(('cg', 'OBJECT', ac, '["%s_gain"]' % ch))
            expr = 'lev*E*g*(1.0-a+a*min(c*cg,1.5))'
        else:
            expr = 'lev*E*g*(1.0-a+a*min(c,1.5))'
    for nm, idt, idb, path in vs:
        v = d.variables.new()
        v.name, v.type = nm, 'SINGLE_PROP'
        v.targets[0].id_type = idt
        v.targets[0].id = idb
        v.targets[0].data_path = path
    d.expression = expr
    o['mx_follow'] = ch


def _channel_hits(scene, name):
    """A channel's hits [(time s, strength)] (from the song's analysis.json: the scene's copy has no hit lists)."""
    return bake.channel_hits(scene, name)


def _channel_level(scene, name, n0, n1):
    """A channel's per-frame value (MX_DATA_Chan), normalised to its loud end (99th percentile), frames n0..n1."""
    ob = bpy.data.objects.get('MX_DATA_Chan')
    if ob is None or ob.type != 'MESH':
        return None
    a = ob.data.attributes.get('ch_' + name)
    if a is None:
        return None
    v = np.empty(len(a.data), dtype=np.float32)
    a.data.foreach_get('value', v)
    sf = transport.start_frame(scene)
    idx = np.clip(np.arange(n0, n1 + 1) - sf, 0, max(len(v) - 1, 0))
    out = v[idx] if len(v) else np.zeros(n1 - n0 + 1)
    top = float(np.percentile(v, 99)) if len(v) else 1.0
    return np.clip(out / max(top, 1e-6), 0.0, 1.0)


def _beat_frames(scene):
    bt, b0 = transport.beat_times(scene)
    downs = set(int(x) for x in transport.downbeats(scene))
    sf, fps = transport.start_frame(scene), transport.fps(scene)
    if len(bt) < 2:
        info = (bake.song_cached(scene) or {}).get('beats') or {}
        bpm = float(info.get('bpm', 120.0) or 120.0)
        t0 = float(info.get('beat0_time', 0.0) or 0.0)
        q = transport.bpb(scene)
        dur = (scene.frame_end - sf) / fps
        k0 = -int(t0 * bpm / 60.0) - 1
        beats = [(sf + (t0 + k * 60.0 / bpm) * fps, k % q == 0) for k in range(k0, int(dur * bpm / 60.0) + 2)]
    else:
        beats = [(sf + float(t) * fps, i in downs) for i, t in enumerate(bt)]
    bars = [f for f, d in beats if d]
    return beats, bars


def _rig_azimuth(scene, frames, heading):
    """Mixxer's orbit camera's angle round the subject on each frame (deg, 0 = the subject's front): the pivot
    driver's turn, from the rig's knobs (keyed or not) and the song's bar and beat channels."""
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        return np.zeros(len(frames))
    frames = np.asarray(frames, dtype=np.float64)

    def knob(k, d):
        fc = None
        ad = ctrl.animation_data
        if ad and ad.action:
            try:
                fc = bake._fcurves(ctrl).find('["%s"]' % k, index=0)
            except Exception:
                fc = None
        if fc is not None:
            return np.asarray([fc.evaluate(float(f)) for f in frames])
        return np.full(len(frames), float(ctrl.get(k, d)))
    m = knob('mode', 0.0)
    n = np.maximum(knob('bars_per_orbit', 8.0), 1e-3)
    d = knob('orbit_dir', 1.0)
    o = knob('orbit_offset', 0.0)
    r = knob('orbit_range', 360.0)
    ph = knob('orbit_phase', 0.0)
    B = _channel_raw(scene, 'bar', frames)
    b = _channel_raw(scene, 'beat', frames)
    turn = B / n
    rot = np.where(m == 0, np.radians(o) + d * np.where(r < 359, np.radians(r) * np.sin(turn * 2 * math.pi),
                                                        turn * 2 * math.pi), 0.0)
    rot = np.where(m == 2, np.radians(o) + 0.12 * np.sin(b / 32 * math.pi), rot)
    rot = np.where(m == 4, np.radians(o) + d * ph * 2 * math.pi, rot)
    return np.degrees(rot) - 90.0 - math.degrees(heading)


def _cam_azimuth(cam, base, heading):
    """A camera's angle round the subject (deg, 0 = its front, +90 = its left), from where it stands."""
    try:
        p = cam.matrix_world.translation - Vector(base)
    except Exception:
        return 0.0
    ch, sh = math.cos(-heading), math.sin(-heading)
    x, y = ch * p.x - sh * p.y, sh * p.x + ch * p.y
    return math.degrees(math.atan2(y, x))


def _channel_raw(scene, name, frames):
    ob = bpy.data.objects.get('MX_DATA_Chan')
    a = ob.data.attributes.get('ch_' + name) if ob is not None and ob.type == 'MESH' else None
    if a is None:
        return np.zeros(len(frames))
    v = np.empty(len(a.data), dtype=np.float32)
    a.data.foreach_get('value', v)
    idx = np.clip(np.asarray(frames, dtype=np.int64) - transport.start_frame(scene), 0, max(len(v) - 1, 0))
    return v[idx].astype(np.float64) if len(v) else np.zeros(len(frames))


def shot_beat_events(scene, it, G=None):
    """(frame, weight) on a music shot's own beats under a camera: where its designed beats fall in the song at the
    laps the camera plays (Bars per Lap, Auto's included; on the beat: counted in the song's beats), its designed
    downbeats strongest. [] for a shot cut to no tempo, Drum Cam or an Empty Camera."""
    from . import shots as SH
    if is_bpm(it):                                    # a BPM Camera: its plan's cuts and hits (the 1s and 4s full),
        p, F0, _F1 = bpm_plan(scene, it, G)          # on the frame at or before each (a cut: its own frame), as the
        if p is None:                                 # lights' own hits: never late
            return []
        return [(float(math.floor(f + F0 - 1 + 1e-6)), BC.beat_weight(p, f, k)) for f, k in BC.hits(p)]
    if it is None or not it.shot or it.drum or it.empty:
        return []
    db = SH.design_bars(it.shot)
    if not db:
        return []
    G = grid(scene) if G is None else G
    F0, F1, B0, N, _bar_s = plan(scene, it, G, _Native(it.shot))
    per_lap = 4.0 * db                                   # the shot's own beats in a lap
    B = B0 + float(it.offset)
    sf, fps = transport.start_frame(scene), transport.fps(scene)
    if it.beat_lock:
        step = 4.0 * N / per_lap                         # song beats from one of its beats to the next
        k0 = float(G.beats(G.time_at_bar(B)))
        kb = float(G.beats(G.time_at_bar(float(it.b0))))
        j = int(math.ceil((kb - k0) / step - 1e-6))
        at = lambda j_: float(G.time_at_beat(k0 + j_ * step))
    else:
        step = N / per_lap                               # bars from one of its beats to the next
        j = int(math.ceil((float(it.b0) - B) / step - 1e-6))
        at = lambda j_: float(G.time_at_bar(B + j_ * step))
    out = []
    while len(out) < 50000:
        f = sf + at(j) * fps
        if f > F1 + 0.5:
            break
        if f >= F0 - 0.5:
            out.append((f, 1.0 if j % 4 == 0 else 0.6))
        j += 1
    return out


_LAST_AZ = {}         # scene name -> the shot cameras' angles from the last apply() ({frame: deg}), for the Lights


def _cameras_at(scene, frames):
    """camera_at for many frames at once (the same answer: the latest camera marker at or before each frame, the
    last of those on one frame, else the scene's camera)."""
    import bisect
    ms = sorted(((m.frame, k, m.camera) for k, m in enumerate(scene.timeline_markers) if m.camera is not None),
                key=lambda x: (x[0], x[1]))
    at = [x[0] for x in ms]
    out = []
    for f in frames:
        i = bisect.bisect_right(at, f) - 1
        out.append(ms[i][2] if i >= 0 else scene.camera)
    return out


def camera_azimuths(scene, frames, shot_az=None, base=None, heading=None):
    """The camera's angle round the subject on each frame (deg, 0 = its front, +90 = its left): a shot camera's from
    apply()'s angles (shot_az; else the last apply()'s), an Empty Camera's from where it stands, Mixxer's orbit
    camera's from its rig. The cameras' own beat lights and the Lights track both read it."""
    if base is None or heading is None:
        base, heading, _size = subject(scene)
    shot_az = _LAST_AZ.get(scene.name, {}) if shot_az is None else shot_az
    cams = _cameras_at(scene, [int(f) for f in frames])
    out = np.zeros(len(frames))
    rig_az = None
    own = {}
    for j, f in enumerate(frames):
        if int(f) in shot_az and cams[j] is not None and cams[j].name in (CAM, CAM_FLAT, CAM_FISH):
            out[j] = shot_az[int(f)]
            continue
        if cams[j] is not None and cams[j].get(EMPTY_TAG):    # an Empty Camera: where it stands
            if cams[j].name not in own:
                own[cams[j].name] = _cam_azimuth(cams[j], base, heading)
            out[j] = own[cams[j].name]
            continue
        if rig_az is None:
            rig_az = _rig_azimuth(scene, frames, heading)
        out[j] = rig_az[j]
    return out


def _lights_follow(scene):
    """The Lights track follows the cameras: their angles, The Camera's Hits, the subject (lights/build.py)."""
    try:
        from .lights import build as LTB
        LTB.after_cameras(scene)
    except Exception as e:
        print('Mixxer lights after the cameras:', e)


def apply_lights(scene, shot_az, prog=None):
    """Key the beat lights of every camera that has them, where it is on (prog: resolve): per light a level per frame
    (Constant), its colour per camera; energy = level x the rig's full power x the master knob (a simple driver)."""
    st = scene.mixxer_shots
    prog = resolve(scene) if prog is None else prog
    vis = {}
    for a, e, u in prog:
        vis.setdefault(u, []).append((a, e))
    act = [(i, it) for i, it in enumerate(st.blocks) if it.lights != 'OFF' and vis.get(it.uid)]
    if not act:
        remove_lights()
        return 0
    base, heading, size = subject(scene)
    if 'mx_beat_lights_power' not in scene.keys() or 'mx_beat_lights_follow' not in scene.keys():
        _power(scene)
    follow = _follow_channel(scene)
    rigs = {}
    if any(it.lights in BL.RING_PATTERNS for _, it in act):
        rigs['RING'] = _rig(scene, 'RING', base, heading, size)
    else:
        _drop_lights('L_Beat_Ring_')
    if any(it.lights == 'TUBES' for _, it in act):
        rigs['TUBE'] = _rig(scene, 'TUBE', base, heading, size)
    else:
        _drop_lights('L_Beat_Tube_')
    f_lo, f_hi = scene.frame_start, scene.frame_end
    frames_all = np.arange(f_lo, f_hi + 1)
    lev = {k: np.zeros((len(v[0]), len(frames_all))) for k, v in rigs.items()}
    colors = {k: [] for k in rigs}
    beats, bars = _beat_frames(scene)
    fps = transport.fps(scene)
    G = grid(scene)
    for i, it in act:
        F0 = max(f_lo, transport.frame_at(scene, float(G.time_at_bar(float(it.b0)))))
        F1 = min(f_hi, transport.frame_at(scene, float(G.time_at_bar(float(it.b1)))) - 1)
        if F1 < F0:
            continue
        fr = np.arange(F0, F1 + 1)
        kind = 'TUBE' if it.lights == 'TUBES' else 'RING'
        objs, lay = rigs[kind]
        bpm = G.bpm_at(round(float(it.b0)), 4)
        bl = 60.0 * fps / max(bpm, 1.0)
        trig = BL.TRIG.get(it.trigger, BL.TRIGGERS[0])
        level = None
        if trig[3] == 'GRID':
            ev = BL.grid_events(beats, bars, it.trigger)
        elif trig[3] == 'SHOT':
            ev = shot_beat_events(scene, it, G) or BL.grid_events(beats, bars, 'BEAT')
        elif trig[3] == 'HITS':
            hits = _channel_hits(scene, trig[4])
            ev = [(transport.start_frame(scene) + t * fps, min(1.0, 0.45 + 0.55 * float(w))) for t, w in hits]
            if not ev:                          # no such stem in this song: the beat instead
                ev = BL.grid_events(beats, bars, 'BEAT')
        else:
            ev = BL.grid_events(beats, bars, 'BEAT')
            level = _channel_level(scene, trig[4], F0, F1)
        # the camera's angle round the subject, for the patterns that follow it
        cam_az = np.zeros(len(fr))
        need = it.lights in ('HALO', 'DRUMS', 'CHASE', 'SIDES')
        if need:
            cam_az = camera_azimuths(scene, fr, shot_az, base, heading)
        second = hats = None
        if it.lights == 'DRUMS':
            kk, sn = _channel_hits(scene, 'kick'), _channel_hits(scene, 'snare')
            if kk and sn:
                sf = transport.start_frame(scene)
                ev = [(sf + t * fps, min(1.0, 0.45 + 0.55 * float(w))) for t, w in kk]
                second = [(sf + t * fps, min(1.0, 0.45 + 0.55 * float(w))) for t, w in sn]
                if st.hats:
                    hats = [(sf + t * fps, 0.25) for t, w in _channel_hits(scene, 'hats')]
        L = BL.levels(it.lights, fr, ev, bl, ang=lay.get('ang'), cam_az=cam_az if need else None, n=len(objs),
                      carriers=lay.get('carriers'), second=second, level=level, hats=hats)
        L = BL.finish(L, it.lights, carriers=lay.get('carriers')) * BL.GAIN.get(it.lights, 1.0) * float(it.power)
        for a, e in vis.get(it.uid, []):                 # only where this camera is on
            Fa, Fe = _seg_frames(scene, G, a, e)
            Fa, Fe = max(Fa, F0), min(Fe, F1)
            if Fe < Fa:
                continue
            lev[kind][:, Fa - f_lo:Fe - f_lo + 1] = L[:, Fa - F0:Fe - F0 + 1]
            colors[kind].append((Fa, tuple(it.color)))
    for kind, (objs, lay) in rigs.items():
        for j, o in enumerate(objs):
            v = lev[kind][j]
            ch = np.ones(len(v), dtype=bool)
            ch[1:] = v[1:] != v[:-1]
            t = frames_all[ch].astype(np.float32)
            if 'mx_lev' not in o.keys():
                o['mx_lev'] = 0.0
            _fcurve_keys(o, '["mx_lev"]', v[ch], t, [True] * len(t))
            cs = sorted(colors[kind]) or [(f_lo, BL.WHITE)]
            ct = [f for f, c in cs]
            cc = np.asarray([c for f, c in cs])
            _fcurve_keys(o.data, 'color', cc, ct, [True] * len(ct))
            o.data.color = cs[0][1]
            if o.data.animation_data is None or not o.data.animation_data.drivers.find('energy') or \
                    o.get('mx_follow', 'NONE') != follow:
                _driver(o, scene)
    return len(act)


# ====================================================================================== hooks
def after_song(scene):
    """A new analysis (tempo, bar 1, stems, sections): the cameras stay on their bars, the keys follow the new
    grid."""
    if not hasattr(scene, 'mixxer_shots'):
        return
    try:
        sync(scene)
        if used(scene):
            apply(scene)                    # (the Lights follow at its end)
        else:
            _touch(scene)
            _lights_follow(scene)
    except Exception as e:
        print('Mixxer section cameras after the song:', e)


def after_env(scene):
    """A new set: what hangs over the subject is measured again and the shots keyed under it."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None or not used(scene) or min(st.box_size) <= 0.0:
        return
    base, heading, size = subject(scene)
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        st.box_head = headroom(scene, base, heading, size)
        st.box_reach = _rig_reach(base, size)
    finally:
        _GUARD['on'] = _g0
    apply(scene)


def after_look(scene):
    """A new Look moves the visualizers: the subject box is measured again (visualizers only)."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None or not used(scene):
        return
    if st.subject == 'VIZ':
        fit_subject(scene)
    after_song(scene)


def _section_spans(scene):
    """[(section, first bar, end bar)] of the arrangement, in bars (the song's grid)."""
    G = grid(scene)
    return [(s, float(G.bars(s['start'])), float(G.bars(s['end']))) for s in song_sections(scene)]


def _uncovered(scene, b0, b1, want=None, least=1.0):
    """The stretches of bars b0..b1 where no camera (that `want` accepts) is on: [(a, e)], each at least `least`
    bars."""
    parts = [(b0, b1)]
    for a0, e0, uid in resolve(scene):
        it = by_uid(scene, uid)[1]
        if it is None or (want is not None and not want(it)):
            continue
        out = []
        for a, e in parts:
            if e0 <= a + EPS or a0 >= e - EPS:
                out.append((a, e))
                continue
            if a0 > a + EPS:
                out.append((a, a0))
            if e0 < e - EPS:
                out.append((e0, e))
        parts = out
    return [(a, e) for a, e in parts if e - a >= least - EPS]


def _lights_at(scene, b, skip_kind=None):
    """The beat lights of the camera on at bar position b ({lights, trigger, color, power}), or None. skip_kind:
    leave out the cameras of that kind of group (the Auto Shots about to be replaced)."""
    if skip_kind:
        # the camera that would be on there without them: the latest-starting of the others (a tie: the higher line)
        st = scene.mixxer_shots
        gids = {g.uid for g in st.groups if g.kind == skip_kind}
        skip = {ln.uid for ln in st.lines if ln.group in gids}
        order = {ln.uid: i for i, ln in enumerate(st.lines)}
        cand = [x for x in st.blocks if x.line not in skip and x.b0 - EPS <= b < x.b1 - EPS and
                not line_muted(scene, line_by_uid(scene, x.line)[1])]
        it = max(cand, key=lambda x: (x.b0, -order.get(x.line, 0))) if cand else None
    else:
        it = block_at(scene, b)[1]
    if it is None or it.lights == 'OFF':
        return None
    return dict(lights=it.lights, trigger=it.trigger, color=tuple(it.color), power=float(it.power))


def _drop_group_kind(scene, kind):
    """The group Auto Shots (AUTO) or Drum Cam for Every Section (DRUM) made before goes, with its cameras."""
    st = scene.mixxer_shots
    for g in [g.uid for g in st.groups if g.kind == kind]:
        for ln in [ln.uid for ln in st.lines if ln.group == g]:
            for u in [it.uid for it in st.blocks if it.line == ln]:
                remove_block(scene, u, prune=False)
            i, _ln = line_by_uid(scene, ln)
            if i >= 0:
                st.lines.remove(i)
        i, _g = group_by_uid(scene, g)
        if i >= 0:
            st.groups.remove(i)
    _normalize(st)


def _sec_name(s, i):
    lab = (s.get('label') or 'Main').title()
    return '%d %s' % (i + 1, lab)


def drum_fill(scene, preset='KICK', overwrite=True, wait=False):
    """Drum Cam for every section: a group of lines on top of the others ('Drum Cam'), a Drum Cam camera per section
    (keeping the beat lights of the camera on there); a Drum Cam group made before is replaced. Not overwriting:
    only the stretches with no camera on get one."""
    st = scene.mixxer_shots
    sync(scene)
    todo = []
    for i, (s, b0, b1) in enumerate(_section_spans(scene)):
        parts = [(b0, b1)] if overwrite else _uncovered(scene, b0, b1,
                                                           want=has_camera)
        for a, e in parts:
            d = dict(drum=True, drum_preset=preset, shot='', empty=False)
            old = _lights_at(scene, a + EPS)
            if old is not None:
                d.update(old)
            todo.append((a, e, d, _sec_name(s, i)))
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        _drop_group_kind(scene, 'DRUM')
        if todo:
            gid = _new_group(st, 'Drum Cam', kind='DRUM', open_=False)
            for k, (a, e, d, nm) in enumerate(todo):
                lu = _new_line(st, nm, gid, at=k)
                _new(st, a, e, d, lu)
        _sort(st)
        _normalize(st)
        st.blocks_v = max(1, st.blocks_v)
        st.lines_v = max(1, st.lines_v)
    finally:
        _GUARD['on'] = _g0
    if min(st.box_size) <= 0:
        fit_subject(scene)
    return apply(scene, wait=wait)


def tempo_segments(scene):
    """The tempo map's parts as [(bar position, bpm)] (one part for a steady song)."""
    out = []
    for e in transport.grid_cache(scene).get('tmap') or []:
        try:
            out.append((float(e.get('bar', 1)) - 1.0, float(e.get('bpm', 0.0))))
        except (TypeError, ValueError):
            pass
    return out


def auto_parts(scene, every=8.0):
    """The stretches Auto Shots puts a camera on: the sections, cut where the tempo really changes (a tempo-map
    part of 4 bars or more, 8 % or more from the one before, at least 2 bars into a section) and every `every` bars
    (0: never). -> [(b0, b1, section, section index)]."""
    from . import shots as SH
    spans = [(b0, b1, (s, i)) for i, (s, b0, b1) in enumerate(_section_spans(scene)) if b1 - b0 > EPS]
    cuts = SH.tempo_changes(tempo_segments(scene))
    out = []
    for b0, b1, (s, i) in spans:
        inner = sorted(c for c in cuts if b0 + 2.0 - EPS <= c <= b1 - 2.0 + EPS)
        edges = [b0] + inner + [b1]
        pieces = [(a, e, (s, i)) for a, e in zip(edges[:-1], edges[1:])]
        out += SH.split_parts(pieces, (), every=every, min_bars=4.0)
    return [(a, e, s, i) for a, e, (s, i) in out]


def _your_spans(scene, skip_kind='AUTO'):
    """[(b0, b1)] of the cameras on lines outside the groups of that kind (your own cameras: a shot, a BPM Camera,
    Drum Cam or an Empty Camera), muted lines left out."""
    st = scene.mixxer_shots
    gids = {g.uid for g in st.groups if g.kind == skip_kind}
    skip = {ln.uid for ln in st.lines if ln.group in gids}
    out = []
    for it in st.blocks:
        if it.line in skip or not has_camera(it):
            continue
        if line_muted(scene, line_by_uid(scene, it.line)[1]):
            continue
        out.append((float(it.b0), float(it.b1)))
    return sorted(out)


def _part_intensity(scene, a, e):
    """The mean intensity over bars a..e (the intensity channel), or None when the song has none."""
    ob = bpy.data.objects.get('MX_DATA_Chan')
    if ob is None or ob.type != 'MESH' or ob.data.attributes.get('ch_intensity') is None:
        return None
    G = grid(scene)
    f0 = transport.frame_at(scene, float(G.time_at_bar(float(a))))
    f1 = max(f0 + 1, transport.frame_at(scene, float(G.time_at_bar(float(e)))))
    v = _channel_raw(scene, 'intensity', np.arange(f0, f1))
    return float(np.mean(v)) if len(v) else None


def auto_fill(scene, overwrite=False, lights=True, wait=False, prefer=None, only=None, every=None, kind=None):
    """A camera for every stretch of the song by its pace: the sections, cut where the tempo really changes and every
    8 bars (st.auto_every), each on a line of its own in a group 'Auto Shots' under the others (closed: one row).
    Each stretch's pace (shots.pace_class: its intensity, else its label, a step calmer in felt half time and faster
    in double time) picks from your favourites (st.auto_prefer_favs / auto_only_favs) that are on the beat (music
    shots): calm the 60 BPM shots, medium the 120, fast the 240, laid on the song's beats at the felt tempo's octave
    (Bars per Lap Auto, beat_lock), taking turns, never the shot of the stretch before; where none of yours fits (and
    not Only), the music shots of its pace (shots.sync_pool: the section's own first). Every camera Auto Shots places
    is on the beat (v21: the free moves it used to fall back on only started on a bar line). Lights: a hidden-light
    shot brings its own pattern on its own beats (Halo, Tubes ...); else lights on the drops and builds; beat lights
    you set stay. overwrite: these
    replace the Auto Shots made before (your own lines stay, on all through: no Auto Shot starts inside one of your
    cameras, shots.around_yours); else only the stretches with no shot, Drum Cam or Empty Camera on get one.
    kind (st.auto_kind): MACHINE the Machine Shots as above; BPM BPM Cameras by the same paces (bpmcams.auto_pool:
    your starred ones first, then the label's own, never one turned down at the stretch's tempo, the fisheye ones only
    in Cycles; taking turns per pace and label, never one of the last two again when the pool allows; a stretch felt
    in half time takes MB8h for MB8, the others at energy 0.7); BOTH the two in turn; EDUARD Eduard_ov's timing and
    moves (auto_fill_eduard: his cut plan, not one camera a stretch)."""
    from . import shots as SH
    from . import songfeel
    st = scene.mixxer_shots
    if ((st.auto_kind or 'MACHINE') if kind is None else kind) == 'EDUARD':
        return auto_fill_eduard(scene, overwrite=overwrite, lights=lights, wait=wait)
    sync(scene)
    prefer = bool(st.auto_prefer_favs) if prefer is None else bool(prefer)
    only = bool(st.auto_only_favs) if only is None else bool(only)
    every = float(st.auto_every or 0) if every is None else float(every)
    kind = (st.auto_kind or 'MACHINE') if kind is None else kind
    # (your favourites that are on the beat: a starred free move stays yours to put in by hand)
    favs = [c for c in SH.favourites() if shot_info(c) is not None and usable(scene, c) and is_music(c)]
    favs_b = [BC.strip(c) for c in SH.favourites() if BC.is_bpm(c)]
    cyc = cycles(scene)
    measured = songfeel.measured(scene)
    by_feel = songfeel.timing_on(scene) and measured
    G = grid(scene)
    used_n = {}
    todo = []
    prev = ''
    recent_b = []                       # the BPM Cameras taken last: not again for two stretches when the pool allows
    parts = auto_parts(scene, every)
    if overwrite:                       # your own cameras stay on all through: no Auto Shot starts inside one
        parts = SH.around_yours(parts, _your_spans(scene))
    n_in = {}
    for a, e, s, i in parts:
        n_in[i] = n_in.get(i, 0) + 1
    seen = {}
    for b0, b1, s, i in parts:
        lab = (s.get('label') or 'Main').title()
        t0, t1 = float(G.time_at_bar(b0)), float(G.time_at_bar(b1))
        inten = _part_intensity(scene, b0, b1) if measured else None
        factor = songfeel.feel_at(scene, t0, t1) if by_feel else 1.0
        cls = SH.pace_class(lab, inten, factor)
        if overwrite:
            stretches = [(b0, b1)]
        else:
            stretches = _uncovered(scene, b0, b1, want=has_camera)
        for a, e in stretches:
            if kind == 'BPM' or (kind == 'BOTH' and len(todo) % 2 == 1):
                bpm = float(G.bpm_at(float(a), max(1, min(4, int(round(e - a))))))
                pool = BC.auto_pool(cls, lab, bpm, cyc, favs=favs_b, prefer=prefer, only=only)
                k = used_n.get(('bpm', cls, lab), 0)              # (each label's own first: a build MB17 ...)
                code = SH.take_turn(pool, k, avoid={prev} | set(recent_b[-2:])) if pool else ''
                used_n[('bpm', cls, lab)] = k + 1
                if code:
                    recent_b.append(code)
                if code:
                    m = len(todo)
                    energy = 1.0
                    if factor < 0.75:                      # felt in half time: MB8 in half time, the rest calmer
                        if code == 'MB8' and bpm_usable(scene, 'MB8h') and 'MB8h' != prev:
                            code = 'MB8h'
                        elif code != 'MB8h':
                            energy = 0.7
                    d = dict(shot='', bpmcam=code, energy=energy, mirror=bool(m % 2), lap_auto=False, lap=1.0,
                             drum=False, empty=False, beat_lock=False)
                    old = _lights_at(scene, a + EPS, skip_kind='AUTO' if overwrite else None)
                    if old is not None:
                        d.update(old)
                    elif lights:
                        if lab == 'Drop':
                            d.update(lights='DRUMS', trigger='KICK')
                        elif lab in ('Build',):
                            d.update(lights='TUBES', trigger='BEAT')
                        elif lab in ('Main', 'Chorus') or cls == 2:
                            d.update(lights='FLASH', trigger='KICK')
                    j = seen.get(i, 0)
                    seen[i] = j + 1
                    nm = _sec_name(s, i) + (' · %d' % (j + 1) if n_in.get(i, 1) > 1 else '')
                    todo.append((a, e, d, nm))
                    prev = code
                    continue
            mine = SH.pace_pool(cls, favs, prefer=prefer, only=only)
            code = None
            if mine:
                k = used_n.get(('fav', cls), 0)
                code = SH.take_turn(mine, k, avoid={prev})
                used_n[('fav', cls)] = k + 1
                if code == prev:
                    # one favourite of this pace and it was on just before: never the same shot twice in a row
                    if only:                     # (the nearest pace's favourites in turn)
                        alt = [c for c in sorted(favs, key=lambda c: abs(SH.shot_class(c) - cls)) if c != prev]
                        k2 = used_n.get(('alt', cls), 0)
                        code = SH.take_turn(alt, k2, avoid={prev}) if alt else code
                        used_n[('alt', cls)] = k2 + 1
                    else:                        # (another music shot of its pace there)
                        code = None
            if code is None:                     # none of yours: the music shots of its pace, on the beat (v21)
                pool = [c for c in SH.sync_pool(lab, cls) if shot_info(c) is not None and usable(scene, c)]
                k = used_n.get(('sync', cls, lab), 0)
                code = SH.take_turn(pool, k, avoid={prev}) if pool else ''
                used_n[('sync', cls, lab)] = k + 1
            m = len(todo)
            d = dict(shot=code, mirror=bool(m % 2), lap_auto=True, drum=False, empty=False,
                     beat_lock=is_music(code))                                  # each at its own speed / on the beat
            old = _lights_at(scene, a + EPS, skip_kind='AUTO' if overwrite else None)
            if old is not None:
                d.update(old)
            elif lights:
                pat = SH.SHOT_LIGHTS.get(code)
                if pat:                                       # its own lights, on its own beats
                    d.update(lights=pat, trigger='SHOT')
                elif lab == 'Drop':
                    d.update(lights='DRUMS', trigger='KICK')
                elif lab in ('Build',):
                    d.update(lights='TUBES', trigger='BEAT')
                elif lab in ('Main', 'Chorus') or cls == 2:
                    d.update(lights='FLASH', trigger='KICK')
            j = seen.get(i, 0)
            seen[i] = j + 1
            nm = _sec_name(s, i) + (' · %d' % (j + 1) if n_in.get(i, 1) > 1 else '')     # ('2 Drop · 3')
            todo.append((a, e, d, nm))
            prev = code
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if overwrite:
            _drop_group_kind(scene, 'AUTO')
            gid = 0
        else:
            gid = next((g.uid for g in st.groups if g.kind == 'AUTO'), 0)
        if todo and not gid:
            gid = _new_group(st, 'Auto Shots', kind='AUTO', open_=False)
        for a, e, d, nm in todo:
            lu = _new_line(st, nm, gid, at=len(st.lines))
            _new(st, a, e, d, lu)
        _sort(st)
        _normalize(st)
        if gid:                                         # the group under every other line
            move_group(scene, gid, len(st.lines))
        st.blocks_v = max(1, st.blocks_v)
        st.lines_v = max(1, st.lines_v)
    finally:
        _GUARD['on'] = _g0
    if min(st.box_size) <= 0:
        fit_subject(scene)
    return apply(scene, wait=wait)


def _song_seed(scene):
    """A seed per song (his plan's moves: the same song plans the same each time)."""
    import zlib
    try:
        nm = (json.loads(scene.get('mixxer_song', '{}')) or {}).get('name', '')
    except Exception:
        nm = ''
    return zlib.crc32(str(nm or scene.name).encode('utf-8')) & 0xFFFF


def auto_fill_eduard(scene, overwrite=False, lights=True, wait=False):
    """Auto Shots with Eduard_ov's timing and moves (Use: Eduard; bpmcams/eduard.py, from the /eduard skill's kit):
    the sections (cut where the tempo really changes, never every N bars: his shots set the pace) in his kinds
    (ed_sections), each laid with his cut plan: shots of 6 to 8 beats (drops 6, 8, 4, 6, 8, 4), builds ending in
    cuts 4, 2, 1 and 1 beats long on the drop, a drop's first shot the Drop Punch, never the same move twice in a row,
    the direction the other way each shot (Mirror), every cut on a beat. Each shot an Eduard camera (a BPM Camera
    with his move: built for its section, his shake on its kicks), a stretch's shots back to back on a line of its
    own in the group 'Auto Shots'. Lights as Auto Shots gives them (a drop Kick & Snare, a build Tubes ...); yours
    stay. overwrite: these replace the Auto Shots made before (your own cameras stay on all through); else only the
    stretches with no camera on get them."""
    from . import shots as SH
    st = scene.mixxer_shots
    sync(scene)
    G = grid(scene)
    kinds = {i: (kind, punch, b0) for b0, _b1, kind, punch, _s, i in ed_sections(scene, G)}
    parts = auto_parts(scene, every=0)
    if overwrite:
        parts = SH.around_yours(parts, _your_spans(scene))
    n_in = {}
    for a, e, s_, i in parts:
        n_in[i] = n_in.get(i, 0) + 1
    seen, stretches = {}, []
    for a, e, s_, i in parts:
        kind, punch, sb0 = kinds.get(i, ('verse', False, a))
        lab = (s_.get('label') or 'Main').title()
        j = seen.get(i, 0)
        seen[i] = j + 1
        nm = _sec_name(s_, i) + (' · %d' % (j + 1) if n_in.get(i, 1) > 1 else '')
        pieces = [(a, e)] if overwrite else _uncovered(scene, a, e, want=has_camera, least=0.25)
        for q, (a2, e2) in enumerate(pieces):
            stretches.append(dict(a=a2, e=e2, kind=kind, punch=punch and abs(a2 - sb0) < 1e-3, label=lab,
                                  name=nm + ('' if len(pieces) == 1 else ' ·%s' % 'abcdefgh'[min(q, 7)])))

    def beat_of(b):
        k = float(G.beats(G.time_at_bar(float(b))))
        return float(round(k)) if abs(k - round(k)) < 1e-3 else k
    plan_in = [dict(kind=x['kind'], k0=beat_of(x['a']), k1=beat_of(x['e']), punch=x['punch']) for x in stretches]
    shots = EDU.cut_plan(plan_in, seed=_song_seed(scene))
    todo = []
    for sh in shots:
        x, pin = stretches[sh['sec']], plan_in[sh['sec']]
        b0 = x['a'] if abs(sh['k0'] - pin['k0']) < 1e-9 else float(G.bars(G.time_at_beat(sh['k0'])))
        b1 = x['e'] if abs(sh['k1'] - pin['k1']) < 1e-9 else float(G.bars(G.time_at_beat(sh['k1'])))
        if b1 - b0 <= EPS:
            continue
        d = dict(shot='', bpmcam=sh['code'], energy=1.0, mirror=sh['dir'] < 0, lap_auto=False, lap=1.0, drum=False,
                 empty=False, beat_lock=False)
        old = _lights_at(scene, b0 + EPS, skip_kind='AUTO' if overwrite else None)
        if old is not None:
            d.update(old)
        elif lights:
            if x['label'] == 'Drop' or x['kind'] == 'drop':
                d.update(lights='DRUMS', trigger='KICK')
            elif x['kind'] == 'build':
                d.update(lights='TUBES', trigger='BEAT')
            elif x['label'] in ('Main', 'Chorus'):
                d.update(lights='FLASH', trigger='KICK')
        todo.append((b0, b1, d, sh['sec']))
    _g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if overwrite:
            _drop_group_kind(scene, 'AUTO')
            gid = 0
        else:
            gid = next((g.uid for g in st.groups if g.kind == 'AUTO'), 0)
        if todo and not gid:
            gid = _new_group(st, 'Auto Shots', kind='AUTO', open_=False)
        lines = {}
        for b0, b1, d, si in todo:
            if si not in lines:
                lines[si] = _new_line(st, stretches[si]['name'], gid, at=len(st.lines))
            _new(st, b0, b1, d, lines[si])
        _sort(st)
        _normalize(st)
        if gid:                                         # the group under every other line
            move_group(scene, gid, len(st.lines))
        st.blocks_v = max(1, st.blocks_v)
        st.lines_v = max(1, st.lines_v)
    finally:
        _GUARD['on'] = _g0
    if min(st.box_size) <= 0:
        fit_subject(scene)
    return apply(scene, wait=wait)


@bpy.app.handlers.persistent
def _on_load(_dummy=None):
    _EVERY_SIG.clear()
    for sc in bpy.data.scenes:
        try:
            if hasattr(sc, 'mixxer_shots'):
                _migrate(sc.mixxer_shots)
            if hasattr(sc, 'mixxer_shots') and sc.get('mixxer_song'):
                sync(sc)
                _beat_light_shadows(sc)
        except Exception as e:
            print('Mixxer section cameras load:', e)


CLASSES = [MixxerShotSection, MixxerCamLine, MixxerCamGroup, MixxerShotBlock, MixxerShots]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_shots = PointerProperty(type=MixxerShots)
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)
    if _on_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)


def unregister():
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    try:
        del bpy.types.Scene.mixxer_shots
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
