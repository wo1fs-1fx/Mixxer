bl_info = {
    "name": "Mixxer",
    "author": "Mixxer",
    "version": (1, 0, 0),
    "blender": (5, 2, 0),
    "location": "3D Viewport > drop audio files; Sidebar > Mixxer",
    "description": "Drag and drop audio: stem splitting, analysis and 3D waveform visualizers (StemSync-compatible)",
    "category": "Animation",
}


def register():
    from . import addon
    addon.register()


def unregister():
    from . import addon
    addon.unregister()
