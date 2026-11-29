"""What an older file keeps of features Mixxer no longer has, put back the way the feature itself left a file when it
was switched off. Nothing is saved: the file only changes on disk if you save it.

  DreamSequence camera (removed in v14: Section Cameras / Machine Shots are the camera system)
      CAM_MX_Dream (its camera, keys and action) is deleted; its timeline markers ('cam ◆ Dream' / 'cam ◇ Orbit')
      go; your own camera markers it had taken get their cameras back; the scene's camera is Mixxer's orbit camera
      again (or, in a StemSync scene, the scene's own camera it started from); the section cameras' markers are made
      again so they hand back to the orbit camera; its settings (scene['mixxer_dream']) are dropped.
"""
import json

import bpy

DREAM_CAM = 'CAM_MX_Dream'
DREAM_KEYS = ('mx_dream_markers', 'mx_dream_saved', 'mx_dream_rig', 'mixxer_dream')
RIG = 'CAM_Mixxer'


def _rig(scene):
    """The camera the DreamSequence camera started from: Mixxer's orbit camera, or a StemSync scene's own."""
    o = bpy.data.objects.get(RIG)
    if o is not None:
        return o
    o = bpy.data.objects.get(scene.get('mx_dream_rig', '') or '')
    return o if o is not None and o.type == 'CAMERA' else None


def has_dream(scene=None):
    scenes = [scene] if scene is not None else list(bpy.data.scenes)
    return bpy.data.objects.get(DREAM_CAM) is not None or any(k in sc.keys() for sc in scenes for k in DREAM_KEYS)


def drop_dream():
    """Remove the DreamSequence camera from an older file. Returns the number of scenes cleaned (0: nothing to do)."""
    cam = bpy.data.objects.get(DREAM_CAM)
    cleaned = []
    for sc in bpy.data.scenes:
        keys = [k for k in DREAM_KEYS if k in sc.keys()]
        uses = cam is not None and (sc.camera == cam or any(m.camera == cam for m in sc.timeline_markers))
        if not keys and not uses:
            continue
        rig = _rig(sc)
        for name in list(sc.get('mx_dream_markers', []) or []):
            m = sc.timeline_markers.get(name)
            if m is not None:
                sc.timeline_markers.remove(m)
        try:
            saved = json.loads(sc.get('mx_dream_saved', '{}') or '{}')
        except Exception:
            saved = {}
        for m in sc.timeline_markers:
            back = bpy.data.objects.get(saved.get('%s@%d' % (m.name, m.frame), '') or '')
            if back is not None:
                m.camera = back
            elif cam is not None and m.camera == cam:
                m.camera = rig
        if cam is not None and sc.camera == cam:
            sc.camera = rig
        for k in keys:
            del sc[k]
        cleaned.append(sc)
    if cam is not None:
        data = cam.data
        act = cam.animation_data.action if cam.animation_data else None
        dact = data.animation_data.action if data is not None and data.animation_data else None
        acts = [a.name for a in (act, dact) if a is not None]
        bpy.data.objects.remove(cam)
        if data is not None and data.users == 0:
            bpy.data.cameras.remove(data)
        for nm in dict.fromkeys(acts):            # (Blender 5 may key the object and its lens on one action)
            a = bpy.data.actions.get(nm)
            if a is not None and a.users == 0:
                bpy.data.actions.remove(a)
    for sc in cleaned:                      # the section cameras hand back to the orbit camera now
        try:
            from . import sectioncams
            sectioncams.refresh_markers(sc)
        except Exception as e:
            print('Mixxer: section camera markers after the DreamSequence camera', e)
    if cleaned or cam is not None:
        print('Mixxer: removed the DreamSequence camera from this file (%d scene%s)' %
              (len(cleaned), '' if len(cleaned) == 1 else 's'))
    return len(cleaned) or (1 if cam is not None else 0)


def clean():
    """Everything above, for the file just opened."""
    if has_dream():
        return drop_dream()
    return 0


def clean_later():
    """At start-up (the add-on registered with a file already open): once Blender lets add-ons change data."""
    def run():
        try:
            clean()
        except Exception as e:
            print('Mixxer legacy clean-up:', e)
        return None
    try:
        bpy.app.timers.register(run, first_interval=0.2)
    except Exception:
        pass
