"""The library's Lights: Mixxer's presets and the engine's templates and kits by group, with their names and what they
do (read from the engine's own catalogue, BL.CATALOG and BL.KITS, so a new review round needs no change here)."""
from . import presets as PR

GROUPS = [('DRUMS', 'Drums', 'Simple lights for the drums: the kick, the snare, the hats, the toms, the crashes'),
          ('A', 'Panels', 'Hidden panels in a ring over the subject (L1-L5)'),
          ('B', 'Tubes', 'Hidden tubes overhead (L6-L9)'),
          ('C', 'Washes', 'A wash overhead, and a key from the camera\'s side for the vocals (L10-L12)'),
          ('D', 'Bulbs', 'Bulbs overhead (L13-L15)'),
          ('E', 'Accents', 'Strobes, blinders, lightning and phrase flashes (L16-L19)'),
          ('F', 'Build', 'A riser into the drop (L20)'),
          ('G', 'Extras', 'LED bars you see, a spot on the subject only, haze (L21-L23)'),
          ('K', 'Kits', 'Several templates at once on one flash cap (K1-K3)'),
          ('ALL', 'All', 'Every preset, template and kit')]
GROUP_NAMES = {k: lab for k, lab, _d in GROUPS}
KIT_NAMES = {'K1': 'Drums', 'K2': 'Full Band', 'K3': 'Metal'}


def engine():
    """The bundled Beat Lights engine (lights/beatlights.py), or None when it isn't there."""
    try:
        from . import beatlights as BL
        return BL
    except Exception:
        return None


def _get(entry, key, default=''):
    if isinstance(entry, dict):
        return entry.get(key, default)
    return getattr(entry, key, default)


def template(code):
    """dict(code, name, group, trigger, rigs, what) of a template or kit, or None."""
    BL = engine()
    if BL is None:
        return None
    if code in getattr(BL, 'CATALOG', {}):
        e = BL.CATALOG[code]
        g = str(_get(e, 'group', '') or '')[:1].upper()
        return dict(code=code, name=_get(e, 'name', code), group=g, trigger=_get(e, 'trigger', ''),
                    rigs=_get(e, 'rigs', ()), what=_get(e, 'what', ''))
    if code in getattr(BL, 'KITS', {}):
        e = BL.KITS[code]
        parts = list(_get(e, 'parts', e if isinstance(e, (list, tuple)) else ()))
        return dict(code=code, name=_get(e, 'name', KIT_NAMES.get(code, code)) if not isinstance(e, (list, tuple))
                    else KIT_NAMES.get(code, code), group='K', trigger='Stems', rigs=(),
                    what=_get(e, 'what', '') if not isinstance(e, (list, tuple)) else ' + '.join(parts),
                    parts=parts)
    return None


def name_of(code, preset=''):
    """The name a block shows: its preset's, else its template's ('L10 Wash Pump')."""
    p = PR.preset(preset) if preset else None
    if p is not None:
        return p[1]
    t = template(code)
    return t['name'] if t else code


def entries(group='ALL'):
    """The library's tiles for a group: [dict(id, code, name, what, preset, group)] (presets first, then the
    templates in catalogue order, then the kits)."""
    out = []
    if group in ('DRUMS', 'ALL'):
        for pid, name, code, _f, what in PR.PRESETS:
            out.append(dict(id=pid, code=code, name=name, what=what, preset=pid, group='DRUMS'))
    if group == 'DRUMS':
        return out
    BL = engine()
    if BL is None:
        return out
    for code in list(getattr(BL, 'CATALOG', {})) + list(getattr(BL, 'KITS', {})):
        t = template(code)
        if t is None:
            continue
        if group in ('ALL', t['group']):
            out.append(dict(id=code, code=code, name=t['name'], what=t['what'], preset='', group=t['group']))
    return out


def search(q):
    words = q.lower().split()
    return [e for e in entries('ALL') if all(w in ('%s %s %s %s' % (e['id'], e['code'], e['name'], e['what'])).lower()
                                             for w in words)]
