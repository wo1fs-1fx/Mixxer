"""Beat Lights in Mixxer: beat-synced white lights on a Lights track of their own in the Studio, separate from the
camera shots (the cameras' own beat lights in sectioncams stay as they are until a file is converted).

  blocks.py     the data: light blocks on bars, on lines (scene.mixxer_lights), and their editing
  presets.py    Mixxer's own presets on top of the templates (the drum presets first)
  beatlights.py the engine, a verbatim copy of the Beat Lights lab's lib/beatlights.py (never edited here)
  flashmeter.py the flash meter, a verbatim copy of the lab's lib/flashmeter.py
  catalog.py    the library's Lights: the presets, templates and kits by group, their names and lines
  song.py       the song for the engine: each block's beat grid, the stems' hits and levels, the clock
  layout.py     the rigs fitted round the subject and their power (pure)
  rigs.py       the lights in Blender: the rigs, their settings, the pivots, L21's bars
  build.py      plans per block (every block on one flash cap, blocks at once merged), Constant keys, drivers
  previews/     each template's and kit's approved clip as a 24-frame strip for the library (from the lab's renders,
                build/make_light_previews.py)

The engine's templates and kits (BL.CATALOG, BL.KITS) are the reviewed light plans; Mixxer only places them on the
song's bars and builds the rigs. The engine is a copy, like the shot kit: Mixxer never reads the lab at run time.
"""
ENGINE_VERSION = '0.3'                               # the copied engine's VERSION (Beat Lights v0.3, Oct 19)
ENGINE_MD5 = 'aa03f8cb1b92ec08e8d75d845b0d2b40'     # its md5 in the lab (lib/beatlights.py)
FLASHMETER_MD5 = '0455e0736cb9f83a3ffb83506eff4376'  # the lab's lib/flashmeter.py
