"""Rendering is Blender's own: F12 renders the frame, Ctrl+F12 (Render > Render Animation) the frame range, with
Blender's Output and Render settings. Mixxer only presets those settings once for a new song (an MP4 with the
song's audio over the song's frames, into ~/Movies/Mixxer/<song>/), and swaps the MP4 for ProRes 4444 with alpha
while the Transparent set is on (back to MP4 after it) as long as the format is still its own preset. Nothing ever
starts rendering by itself.

Blender renders in the foreground with the UI still running, so every Mixxer timer and handler skips its work while
a render runs (`rendering()`), and the preset turns on Render > Lock Interface.
"""
import os

import bpy

from . import paths

KEY = 'mx_output_preset'     # 'MP4' / 'ALPHA' while the output is Mixxer's preset


def rendering():
    try:
        return bpy.app.is_job_running('RENDER') or bpy.app.is_job_running('RENDER_PREVIEW')
    except Exception:
        return False


def _set(obj, attr, value):
    try:
        setattr(obj, attr, value)
        return True
    except Exception:
        return False


def _video(r, alpha):
    im, f = r.image_settings, r.ffmpeg
    _set(im, 'media_type', 'VIDEO')        # Blender 5: the media type first, then the format
    _set(im, 'file_format', 'FFMPEG')
    if alpha:
        _set(f, 'format', 'QUICKTIME')
        _set(f, 'codec', 'PRORES')
        _set(f, 'ffmpeg_prores_profile', '4444')
        _set(im, 'color_mode', 'RGBA')
        _set(f, 'audio_codec', 'PCM')
    else:
        _set(f, 'format', 'MPEG4')
        _set(f, 'codec', 'H264')
        _set(f, 'constant_rate_factor', 'HIGH')
        _set(f, 'ffmpeg_preset', 'GOOD')
        _set(im, 'color_mode', 'RGB')
        _set(f, 'audio_codec', 'AAC')
        _set(f, 'audio_bitrate', 320)
    _set(f, 'audio_mixrate', 48000)
    _set(f, 'audio_channels', 'STEREO')


def folder(scene, info=None):
    from . import bake
    info = info or bake.song(scene) or {}
    name = paths.slug(info.get('name', '') or 'mixxer')
    return os.path.join(os.path.expanduser('~/Movies/Mixxer'), name), name


def preset(scene, info=None, force=False):
    """Blender's output settings for this song, once (later changes are yours). -> True when it set them."""
    if scene.get(KEY) and not force:
        return False
    r = scene.render
    d, name = folder(scene, info)
    r.filepath = os.path.join(d, name + '_')
    _set(r, 'use_file_extension', True)
    if not scene.get('mx_output_size'):          # the size only the first time ever: a vertical edit stays
        r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
        scene['mx_output_size'] = 1
    alpha = bool(r.film_transparent)
    _video(r, alpha)
    _set(r, 'use_compositing', True)            # Visual FX and the grade are in the compositor
    _set(r, 'use_sequencer', True)              # the song's strips: the video's audio
    _set(r, 'use_lock_interface', True)
    scene[KEY] = 'ALPHA' if alpha else 'MP4'
    return True


def _is_preset(scene):
    r = scene.render
    p = scene.get(KEY)
    if p not in ('MP4', 'ALPHA') or r.image_settings.file_format != 'FFMPEG':
        return False
    return (p == 'MP4' and r.ffmpeg.codec == 'H264') or (p == 'ALPHA' and r.ffmpeg.codec == 'PRORES')


def match_alpha(scene):
    """After a set change: ProRes 4444 with alpha for the Transparent set, MP4 otherwise (only while the output is
    still Mixxer's own preset)."""
    if not _is_preset(scene):
        return False
    want = 'ALPHA' if scene.render.film_transparent else 'MP4'
    if scene.get(KEY) == want:
        return False
    _video(scene.render, want == 'ALPHA')
    scene[KEY] = want
    return True


# formats by the names they go by (the render button's label)
NAMES = {'PNG': 'PNG', 'JPEG': 'JPEG', 'JPEG2000': 'JPEG 2000', 'TIFF': 'TIFF', 'WEBP': 'WebP', 'OPEN_EXR': 'OpenEXR',
         'OPEN_EXR_MULTILAYER': 'OpenEXR', 'TARGA': 'Targa', 'BMP': 'BMP', 'MPEG4': 'MP4', 'QUICKTIME': 'QuickTime',
         'MKV': 'MKV', 'WEBM': 'WebM', 'AVI': 'AVI'}


def draw(layout, context):
    """The Mixxer panel's render row (v55: buttons, where a line of text named the keys): Blender's own render of the
    frame (F12) and of the song (Ctrl F12), and the folder it goes to."""
    sc = context.scene
    r = sc.render
    if r.image_settings.file_format == 'FFMPEG':
        what = 'ProRes 4444 + alpha' if r.ffmpeg.codec == 'PRORES' else \
            ('MP4 with the song' if r.ffmpeg.codec == 'H264' else NAMES.get(r.ffmpeg.format, r.ffmpeg.format.title()))
    else:
        ff = r.image_settings.file_format
        what = NAMES.get(ff, ff.replace('_', ' ')) + ' frames'
    col = layout.column(align=True)
    row = col.row(align=True)
    row.scale_y = 1.2
    op = row.operator('render.render', text='Render Frame', icon='RENDER_STILL')
    op.animation, op.use_viewport = False, True
    op = row.operator('render.render', text='Render ' + what, icon='RENDER_ANIMATION')
    op.animation, op.use_viewport = True, True
    d = os.path.dirname(bpy.path.abspath(r.filepath)) or r.filepath
    row = col.row(align=True)
    row.label(text=d.replace(os.path.expanduser('~'), '~'), icon='BLANK1')
    if d and os.path.isdir(d):
        row.operator('mixxer.reveal', text='', icon='FILE_FOLDER').path = d
