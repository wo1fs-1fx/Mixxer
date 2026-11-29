"""Mixxer's presets on top of the Beat Lights templates: a template with a trigger (and later a pace or energy) under a
name of its own, so the simplest uses are one drag away. The drum presets come first in the library's Lights.

Each preset is a reviewed template as the user approved it; a trigger only swaps the beat grid for a stem's hits in
the templates that answer the grid (the engine's `events`), so every hit stays on its sound's frame and under the
flash cap.
"""
DRUMS = 'DRUMS'

# (id, name, template or kit, fields, what it does)
PRESETS = [
    ('D1', 'Kick Pump', 'L10', {}, 'A big light overhead punches to full on every kick and falls back'),
    ('D2', 'Kick Flash', 'L1', {'trigger': 'KICK'}, 'Every hidden panel flashes on the kicks'),
    ('D3', 'Snare Backlight', 'L3', {'trigger': 'SNARE'}, 'The panel behind the subject flashes on the snares: '
                                                          'a rim of light'),
    ('D4', 'Kick & Snare', 'L2', {}, 'The kick lights the camera\'s half of the ring, the snare the back half'),
    ('D5', 'Snare Strobe', 'L16', {}, 'Two strobes for one frame on every snare and crash'),
    ('D6', 'Hat Sparkle', 'L13', {}, 'Each hi-hat pops a few bulbs overhead; more on each downbeat'),
    ('D7', 'Tom Run', 'L14', {}, 'Fills travel along a row of bulbs, high toms right, the floor tom left'),
    ('D8', 'Crash Blinder', 'L17', {}, 'Blinders from the camera\'s side on the crashes, softer on the beats'),
    ('D9', 'Full Drums', 'K1', {}, 'The drum kit: blinders, kick and snare, hi-hat bulbs and tom runs together'),
]
BY_ID = {p[0]: p for p in PRESETS}


def preset(pid):
    """(id, name, code, fields, what) of a preset id, or None."""
    return BY_ID.get(pid)


def fields_for(pid):
    """A block's fields for a preset: its template and trigger (the rest stays as the block has it)."""
    p = BY_ID.get(pid)
    if p is None:
        return None
    d = {'code': p[2], 'preset': p[0], 'trigger': 'OWN'}
    d.update(p[3])
    return d
