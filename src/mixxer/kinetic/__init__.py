"""
Kinetic - simple animations, machine-wide material effects, lights, weather and Sanctus Library tools for Blender 5.x.

  Material FX     17 Sanctus spin-offs that sweep the whole machine at once, most with pattern variants (sweep,
                  radial, ring, cells, blocks, noise, slices, spiral): scan reveal, dissolve, wire reveal, hologram,
                  blueprint, glitch, rust, paint peel, mud, wet, heat, overgrowth, colour shift, strobe, caustic wash,
                  LED skin, thin-film iridescence. One shared Settings group per effect = one place to change colours.
  3D growth       moss cushions, grass tufts, mud clumps, thrown-mud splashes and clear water droplets that grow with
                  the Overgrowth / Mud Rise progress
  Paint jobs      the Sanctus car paint refurbished for machines: Kubota orange, Cat yellow, JLG orange + cream,
                  Deere, Komatsu, Hitachi, JCB, Volvo, Genie or any colour; factory, fleet or hard-worn finish
  Surface looks   weathering layered over the machine's own materials, on copies (one click back): sun-faded and
                  dusty, oil and grease, snow and frost (3D snow on the tops, icicles), fire damage, cement splatter
  Vegetation      real grass from your vegetation library round the machine (hugging it, in patches, swaying in a
                  breeze that loops) and sprouting from its tops with the Overgrowth effect
  Light FX        flicker, pulse, strobe, rotating beacon (per-beam colours, spill control), LED strobe beacon,
                  work light from a lamp mesh, fade, colour cycle, colour palettes
  Looks           the effect looks kept in the review rounds, one click each (effect, pattern, colours, timing)
  Weather & sky   looping rain box with splashes (+ soak, lightning), raindrops bursting on the machine itself,
                  rain on surfaces (the Rain Shader as a water coat over any material: drizzle / steady / downpour),
                  the Sanctus sky with a matching sun lamp (or a full day that loops, finer clouds), mud ground (flat,
                  or displaced with tyre / crawler ruts)
  Geometry FX     Ball Action (the subject as balls in its own colours: drop, micro drop, twist, spiral, wring,
                  black hole, stretch, wave, exploded view, glitch blocks, slice glitch, burst, swell, and random
                  motions of any length: popcorn, swarm, scramble, chaos current, random chunks, jitter, rain in),
                  fireflies, a soft glow shell
  Object motion   turntable, spin, float, bob, swing, pop / drop / slide in, pulse, rumble; key rig properties
  Sanctus         load any library material by name, then drive / key / step its animation inputs; wear layers
                  (Sanctus smart modules over your own paint: worn, dusty, crevice rust, grime)
  Preview         one-click EEVEE preview MP4

Camera moves are not part of Kinetic: camera shots live in their own tools; previews just frame the effect.
Timing presets: Linear, Hard S, Expo S, Inverse S, Landing, Glide, Launch, Overshoot, Bounce, Hold, Step.
Everything is plain keyframes and simple-expression drivers: editable, no auto-run needed.
The same modules work headless:  sys.path.insert(0, '<folder containing kinetic>'); from kinetic import fx, motion ...
"""
bl_info = {
    'name': 'Kinetic',
    'author': 'Sanctus Lab (built with Claude)',
    'version': (1, 6, 0),
    'blender': (4, 2, 0),
    'location': '3D Viewport > Sidebar (N) > Kinetic',
    'description': 'Machine-wide material effects, lights, weather, simple animations and Sanctus animation helpers',
    'category': 'Animation',
}

_MODULES = ('core', 'nodes', 'fxlib', 'fx_reveal', 'fx_weather', 'fx_light', 'fx', 'preview', 'sanctus', 'materials',
            'props', 'scatter', 'gnfx', 'geofx', 'weather', 'world', 'motion', 'looks', 'vegetation', 'surface',
            'paint', 'ui')

if 'bpy' in locals():
    import importlib
    for _m in _MODULES:
        if _m in locals():
            importlib.reload(locals()[_m])

import bpy  # noqa: E402
from . import (core, nodes, fxlib, fx_reveal, fx_weather, fx_light, fx, preview, sanctus, materials,  # noqa: E402,F401
               props, scatter, gnfx, geofx, weather, world, motion, looks, vegetation, surface, paint)


def register():
    from . import ui
    ui.register()


def unregister():
    from . import ui
    ui.unregister()
