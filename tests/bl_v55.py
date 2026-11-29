"""v55: the clean-up before the presets were finished ("go through the app and just sort of check and make sure
everything is still working - that the UI is cluttered with buttons we dont need and that all the presets are dynamic
and editable in terms of color shape etc given the certain presets natures").

  the panels: the Mixxer tab opens as three panels (Mixxer, Presets, Preset Settings), every other one closed; the
    panels whose start changed under new names (a file remembers how it last saw a panel by its name); the Studio's
    own copy of Section Cameras; the song panel's Render buttons, its output folder, the live audio folded away; no
    heading over nothing in Shape & Motion, for every visualizer group; the notes that had gone stale off the panels
  the surfaces' fold (materials.knob_live, on surfaces built for the test): a knob counts when its node leads to the
    output with the constants folded - behind a mix at 0 or 1 only the side it takes, behind a product with 0 only the
    0, behind an emission of strength 0 only the strength; a driven value is not a constant; a Principled BSDF that
    only emits takes no light
  Preset Settings, on presets: only what can change the picture (Rolling HUD without the haze it has not, Glitch
    Grid's lights and haze colour gone with nothing to take light, its haze's density kept); the set is part of the
    preset (Cable Throat, all set and no visualizer, with its eleven knobs; every knob of a stage, not three); the
    whole picture turned where no colour is a knob (Layered Type, an FX Playlist design with no palette), and put back;
    Effects lists a visualizer's inputs Blender counts as used, the customizer greys the others, and both follow as
    they are set; a colour comes in and goes out without the masters moving; the quiet controls folded away, by the
    list the audit wrote; Bloom with where it starts; every sampled preset with something to colour and to shape
  rendered (all): the whole-picture Hue changes the picture and Reset brings it back; saved and opened again

Blender -b --factory-startup --python bl_v55.py -- <src> <analysis_dir> <out_dir> [all|norender]
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
WHAT = argv[3] if len(argv) > 3 else 'all'
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'info': {}}
N_PRESETS = 498
OPEN = ['song', 'presets', 'preset_adjust']         # (the Mixxer tab as it opens)


def log(*a):
    print('MXV55', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


class Rec:
    """A stand-in layout that writes down what it is given: each property (with its owner), button and label, the
    layout panels it sits in, and whether it was drawn greyed out."""
    def __init__(self, out=None, path=(), off=False):
        object.__setattr__(self, 'out', out if out is not None else [])
        object.__setattr__(self, 'path', path)
        object.__setattr__(self, 'st', {'off': bool(off)})

    def __setattr__(self, k, v):
        if k in ('active', 'enabled'):
            self.st['off'] = not v

    def __getattr__(self, k):
        if k in ('enabled', 'active'):
            return not self.st['off']
        if k.startswith(('scale', 'ui_units')):
            return 1.0
        return lambda *a, **kw: Rec(self.out, self.path, self.st['off'])

    def label(self, text='', **kw):
        self.out.append({'kind': 'label', 'text': str(text), 'path': self.path})

    def operator(self, idname, text=None, **kw):
        e = {'kind': 'op', 'id': idname, 'text': text, 'path': self.path, 'args': {}}
        self.out.append(e)

        class _O:
            def __setattr__(s, k, v):
                e['args'][k] = v
        return _O()

    def prop(self, data, prop, text=None, **kw):
        t = text
        if t is None:
            try:
                t = data.bl_rna.properties[prop].name or prop
            except Exception:
                t = prop
        elif t == '' and self.out and self.out[-1]['kind'] == 'label':
            t = self.out[-1]['text']
        self.out.append({'kind': 'prop', 'data': data, 'prop': prop, 'text': str(t), 'path': self.path,
                         'grey': self.st['off']})

    def panel(self, idname, default_closed=False):
        self.out.append({'kind': 'section', 'id': idname, 'closed': bool(default_closed), 'path': self.path})
        return (Rec(self.out, self.path + ('hdr:' + idname,), self.st['off']),
                Rec(self.out, self.path + (idname,), self.st['off']))


class Fake:
    def __init__(self):
        self.layout = Rec()


def drawn(fn, *a):
    """What a draw function gives a layout: (entries, the error if it raised)."""
    L = Rec()
    try:
        fn(L, *a)
        return L.out, None
    except Exception:
        return L.out, traceback.format_exc()[-500:]


def titles(out):
    """{layout panel id: its heading}"""
    t = {}
    for e in out:
        if e['kind'] == 'label' and e['path'] and e['path'][-1].startswith('hdr:'):
            t.setdefault(e['path'][-1][4:], e['text'])
    return t


def props(out, section=None, quiet=None):
    """The properties drawn [(text, entry)], in the layout panel whose id ends the way asked (None: all; quiet: only
    / never inside a 'No effect in this preset' fold)."""
    got = []
    for e in out:
        if e['kind'] != 'prop':
            continue
        body = [p for p in e['path'] if not p.startswith('hdr:')]
        inq = any(p.startswith('MIXXER_adj_quiet_') for p in body)
        if quiet is not None and inq != quiet:
            continue
        if section is not None and not any(p == section for p in body):
            continue
        got.append((e['text'], e))
    return got


def names(out, section=None, quiet=None):
    return [t for t, _e in props(out, section, quiet)]


def frame_px(sc, path, f, pct=12):
    from mixxer import output
    r = sc.render
    output._set(r.image_settings, 'media_type', 'IMAGE')
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.resolution_percentage = pct
    sc.eevee.taa_render_samples = 4
    sc.frame_set(f)
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    px = np.asarray(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[..., :3].copy()
    bpy.data.images.remove(img)
    return px


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, adjust_quiet, bake, defaults, ui
    from mixxer.viz import envs, fxplaylist, groups, layers, materials
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    P = defaults.PRESETS
    FL = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start)) + int(20 * info['fps'])
    check('%d presets, as v54 left them: the clean-up adds and drops none' % N_PRESETS,
          len(defaults.ORDER) == N_PRESETS == len(set(defaults.ORDER)), len(defaults.ORDER))

    # ================================================================== the panels
    specs = {sp.key: sp for sp in ui.SPECS}
    cls_of = {c.mx_spec.key: c for c in ui.PANELS}
    shown0 = bool(cls_of['preset_adjust'].poll(bpy.context))        # (nothing on yet: no Preset Settings panel)
    top = [sp for sp in ui.SPECS if sp.parent is None and sp.section != 'STUDIO']
    open_ = [sp.key for sp in top if 'DEFAULT_CLOSED' not in cls_of[sp.key].bl_options]
    check('the Mixxer tab opens as three panels - Mixxer, Presets, Preset Settings - and the other %d closed'
          % (len(top) - len(open_)), open_ == OPEN and len(top) >= 12, open_)
    renamed = sorted(ui.RESTATED)
    check('the %d panels whose start changed are registered under new names (a file keeps how it last saw a panel '
          'by its name), every one of them closed, no panel left under an old name' % len(renamed),
          all(cls_of[k].__name__ == 'MIXXER_PT_%s_%s' % (k, ui.RESTATED[k]) and
              getattr(bpy.types, cls_of[k].__name__, None) is cls_of[k] and
              getattr(bpy.types, 'MIXXER_PT_' + k, None) is None and specs[k].closed for k in renamed) and
          len(renamed) == 13, renamed)
    check('children name their parent as it is now (a panel under Track is under the renamed Track)',
          all(getattr(c, 'bl_parent_id', '') == ui._pid('PROPS', c.mx_spec.parent) for c in ui.PANELS
              if c.mx_spec.parent) and all(getattr(bpy.types, ui._pid('PROPS', sp.parent), None) is not None
                                           for sp in ui.SPECS if sp.parent))
    check('Section Cameras & Beat Lights: the Mixxer tab\'s (closed, no longer shown in the Studio too) and the '
          'Studio\'s own copy with its Shot Library',
          not specs['shots'].props_all and specs['shots'].closed and specs['st_shots'].section == 'STUDIO' and
          specs['st_shots_lib'].parent == 'st_shots' and specs['st_shots'].label == specs['shots'].label)
    errs = {}
    drawn_ = {}
    defaults.apply('MD_ROLLINGHUD', sc)
    for sp in ui.SPECS:
        if sp.key == 'library' and bpy.context.region is None:
            continue                            # (the Studio's library lays itself out by its region's width)
        fp = Fake()
        try:
            sp.draw(fp, bpy.context)
        except Exception:
            errs[sp.key] = traceback.format_exc()[-300:]
        drawn_[sp.key] = fp.layout.out
    check('every one of the %d panels draws with a preset on' % len(drawn_), not errs and len(drawn_) >= 43, errs)
    song = drawn_['song']
    rr = [e for e in song if e['kind'] == 'op' and e['id'] == 'render.render']
    live_sec = [e for e in song if e['kind'] == 'section' and e['id'] == 'MIXXER_song_live']
    in_live = [e for e in song if 'MIXXER_song_live' in e['path'] and e['kind'] in ('op', 'prop')]
    check('the song panel: Render Frame and %s as buttons (no line naming F12), the output folder, live audio '
          'folded away with its %d controls inside' % ((rr[1]['text'] if len(rr) > 1 else '?'), len(in_live)),
          len(rr) == 2 and rr[0]['args'].get('animation') is False and rr[1]['args'].get('animation') is True and
          rr[0]['text'] == 'Render Frame' and rr[1]['text'].startswith('Render ') and
          rr[1]['text'] != 'Render Png frames' and
          not any('F12' in e.get('text', '') for e in song if e['kind'] == 'label')
          and len(live_sec) == 1 and live_sec[0]['closed'] and len(in_live) >= 1,
          [(e['text'], e['args']) for e in rr])
    pr = drawn_['presets']
    check('the Presets panel starts with the gallery (no paragraph before it)',
          bool(pr) and pr[0]['kind'] != 'label' and sum(1 for e in pr[:6] if e['kind'] == 'label') <= 1,
          [e['kind'] for e in pr[:6]])
    check('Shape & Motion without the Show data inputs switch; Optional Models without the note waiting since October',
          not any(e['kind'] == 'prop' and e['prop'] == 'show_data' for e in drawn_['layer_shape']) and
          not any('waiting for your answer' in e.get('text', '') for e in drawn_['song_models']))
    # no heading over nothing, for every visualizer group
    empty, n_groups, n_heads = [], 0, 0
    me = bpy.data.meshes.new('v55_probe')
    ob = bpy.data.objects.new('v55_probe', me)
    sc.collection.objects.link(ob)
    md = ob.modifiers.new('probe', 'NODES')
    t0 = time.time()
    for gname in sorted(groups.BUILDERS):
        try:
            t = groups.ensure(gname)
        except Exception:
            empty.append((gname, traceback.format_exc()[-160:]))
            continue
        if not any(i.item_type == 'PANEL' for i in t.interface.items_tree):
            continue
        md.node_group = t
        out, err = drawn(ui.draw_modifier_inputs, md)
        n_groups += 1
        heads = titles(out)
        n_heads += len(heads)
        for pid, title in heads.items():
            if not props(out, pid):
                empty.append((t.name, title))
        if err:
            empty.append((t.name, err[-120:]))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    check('Shape & Motion draws no heading over nothing: %d headings of %d groups (every visualizer and set piece '
          'built), each with a setting under it (%.0f s)' % (n_heads, n_groups, time.time() - t0),
          n_groups >= 100 and not empty, empty[:6])
    save()

    # ================================================================== the surfaces' fold
    def surface(name):
        m = bpy.data.materials.new(name)
        nt = m.node_tree
        if nt is None:
            m.use_nodes = True
            nt = m.node_tree
        nt.nodes.clear()
        return m, nt, nt.nodes, nt.links

    def live(m, *knobs):
        materials.forget_reach()
        return tuple(materials.knob_live(m, k) for k in knobs)

    m, nt, N, L = surface('v55_fold')
    out_, em = N.new('ShaderNodeOutputMaterial'), N.new('ShaderNodeEmission')
    mix = N.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    ka, kb, kf, loose = N.new('ShaderNodeRGB'), N.new('ShaderNodeRGB'), N.new('ShaderNodeValue'), N.new('ShaderNodeRGB')
    ka.name, kb.name, kf.name, loose.name = 'KA', 'KB', 'KF', 'KLOOSE'
    L.new(ka.outputs[0], mix.inputs[6])
    L.new(kb.outputs[0], mix.inputs[7])
    L.new(mix.outputs[2], em.inputs['Color'])
    L.new(em.outputs[0], out_.inputs['Surface'])
    mix.inputs[0].default_value = 0.5
    half = live(m, 'KA', 'KB', 'KLOOSE')
    mix.inputs[0].default_value = 0.0
    at0 = live(m, 'KA', 'KB')
    mix.inputs[0].default_value = 1.0
    at1 = live(m, 'KA', 'KB')
    check('a knob counts when its node leads to the surface\'s output: both colours of a mix at a half, only the '
          'first at 0, only the second at 1; a node wired to nothing never',
          half == (True, True, False) and at0 == (True, False) and at1 == (False, True), half, at0, at1)
    lk = L.new(kf.outputs[0], mix.inputs[0])
    kf.outputs[0].default_value = 0.0
    by_knob0 = live(m, 'KA', 'KB', 'KF')
    kf.outputs[0].default_value = 0.3
    by_knob = live(m, 'KA', 'KB', 'KF')
    kf.outputs[0].default_value = 0.0
    fc = nt.driver_add('nodes["KF"].outputs[0].default_value')
    fc.driver.expression = '0.0'
    driven = live(m, 'KA', 'KB', 'KF')
    nt.driver_remove('nodes["KF"].outputs[0].default_value')
    check('the factor may be another knob: at 0 the second colour is out and the knob itself stays (turning it up '
          'brings the colour in); a value a driver sets is not a constant - the song moves it, both colours count',
          by_knob0 == (True, False, True) and by_knob == (True, True, True) and driven == (True, True, True),
          by_knob0, by_knob, driven)
    L.remove(lk)
    mix.inputs[0].default_value = 0.5
    mul = N.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    amt, lvl = N.new('ShaderNodeValue'), N.new('ShaderNodeValue')
    amt.name, lvl.name = 'KAMT', 'KLVL'
    L.new(amt.outputs[0], mul.inputs[0])
    L.new(lvl.outputs[0], mul.inputs[1])
    L.new(mul.outputs[0], em.inputs['Strength'])
    amt.outputs[0].default_value, lvl.outputs[0].default_value = 0.0, 2.0
    x0 = live(m, 'KAMT', 'KLVL', 'KA')
    amt.outputs[0].default_value = 1.0
    x1 = live(m, 'KAMT', 'KLVL', 'KA')
    check('a product with 0: only the 0 counts (the dashes\' length counts for nothing while there are no dashes), '
          'and an emission of strength 0 shows no colour; with the amount up all of them count',
          x0 == (True, False, False) and x1 == (True, True, True), x0, x1)
    m2, nt2, N2, L2 = surface('v55_lit')
    o2, pb = N2.new('ShaderNodeOutputMaterial'), N2.new('ShaderNodeBsdfPrincipled')
    L2.new(pb.outputs[0], o2.inputs['Surface'])
    rough, ecol = N2.new('ShaderNodeValue'), N2.new('ShaderNodeRGB')
    rough.name, ecol.name = 'KR', 'KE'
    L2.new(rough.outputs[0], pb.inputs['Roughness'])
    L2.new(ecol.outputs[0], pb.inputs['Emission Color'])
    pb.inputs['Emission Strength'].default_value = 2.0
    materials.forget_reach()
    lit_plain = (materials.takes_light(m2),) + live(m2, 'KR', 'KE')
    pb.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    pb.inputs['Specular IOR Level'].default_value = 0.0
    materials.forget_reach()
    lit_screen = (materials.takes_light(m2),) + live(m2, 'KR', 'KE')
    pb.inputs['Emission Strength'].default_value = 0.0
    dark = live(m2, 'KE')
    materials.forget_reach()
    check('what takes light: a Principled BSDF does, with its roughness; one that only emits - a black base, nothing '
          'glossy (the screens, the phosphor) - does not, and its roughness counts for nothing; an emission (above) '
          'never; an emission colour at strength 0 shows nothing',
          lit_plain == (True, True, True) and lit_screen == (False, False, True) and dark == (False,) and
          not materials.takes_light(m), lit_plain, lit_screen, dark)
    for mm in (m, m2):
        bpy.data.materials.remove(mm)
    save()

    # ================================================================== Preset Settings on presets
    def settings(key=None):
        """The preset put on (None: as it is), Preset Settings drawn: (entries, error, the trace)."""
        if key is not None:
            defaults.apply(key, sc)
            bpy.context.view_layer.update()
        adjust.TRACE = []
        try:
            out, err = drawn(adjust.draw, bpy.context)
            return out, err, list(adjust.TRACE)
        finally:
            adjust.TRACE = None

    adj = sc.mixxer_adj
    # ---- only what can change the picture
    out, err, tr = settings('MD_ROLLINGHUD')
    col, eff = names(out, 'MIXXER_adj_colour'), names(out, 'MIXXER_adj_effects')
    o_ = layers.layer_objects()[0]
    mo = layers.viz_mod(o_)
    panels_ = [i for i in mo.node_group.interface.items_tree if i.item_type == 'PANEL']
    ins = []
    for i in layers._iface_inputs(mo.node_group):   # (what Shape & Motion shows: as ui.draw_modifier_inputs picks)
        if getattr(mo.properties.inputs, i.identifier, None) is None:
            continue
        par = next((p for p in panels_ if i.parent == p), None)
        if (par is None and i.socket_type != 'NodeSocketGeometry') or (
                par is not None and not par.name.startswith('Data') and i.socket_type != 'NodeSocketMaterial'):
            ins.append(i.name)
    sm = [t for t, e in props(out) if any(p.startswith('MIXXER_adj_viz_') for p in e['path'])]
    check('Rolling HUD: its colours are the two it draws with (%s) - no haze and no cloud glow where there is none, '
          'no roughness on a screen; Effects %d settings; Shape & Motion every one of its %d inputs under its own '
          'panels' % (', '.join(col[3:]), len(eff), len(sm)),
          err is None and col == ['Hue', 'Saturation', 'Glow', 'Accent', 'Peaks'] and 'Roughness' not in eff and
          'Haze' not in col and sorted(sm) == sorted(ins) and len(sm) >= 25, err, col, eff)
    ids = [t[0] for t in tr]
    check('every control of Colour, Effects and the customizers has a name of its own for the audit (%d here)'
          % len(ids), len(ids) == len(set(ids)) >= 12 and all(i.split('|')[0] in 'CESTHF' for i in ids),
          [i for i in ids if ids.count(i) > 1][:4])
    out, err, tr = settings('DK_GLITCHGRID')
    kinds_ = sorted(set(it.kind for it in adj.items))
    gmat = adjust._layer_mats(layers.layer_objects()[0])[0]
    check('Glitch Grid, a screen in the dark: its surface takes no light and no light is lit, so the haze - there, '
          'with nothing to show its colour - is listed by its density under Effects and not by a colour',
          err is None and kinds_ == ['MAT'] and not materials.takes_light(gmat) and not adjust._any_light() and
          adjust._haze() is not None and not adjust._haze()[1] and 'Haze' in names(out, 'MIXXER_adj_effects') and
          'Haze' not in names(out, 'MIXXER_adj_colour'), kinds_, adjust._haze())
    # ---- the set is part of the preset
    out, err, tr = settings('DK_THROAT')
    eff = names(out, 'MIXXER_adj_effects')
    c = envs.ctrl()
    knobs = [k for k in c.get('mx_knobs', []) if k in c.keys()]
    labels_ = [e['text'] for e in out if e['kind'] == 'label']
    check('Cable Throat, all set and no visualizer, has its settings: the panel is shown (it is not while nothing is '
          'on), with its name, the %d knobs of its stage (%s ...), the set\'s accent and its lights\' colours' % (
              len(knobs), ', '.join(eff[:4])),
          err is None and not shown0 and bool(cls_of['preset_adjust'].poll(bpy.context)) and
          not layers.layer_objects() and len(knobs) >= 11 and len(eff) >= len(knobs) and
          {'Speed', 'Jolt', 'Glow', 'Swell'} <= set(eff) and any(t.startswith('Cable Throat') for t in labels_) and
          not any('Put on a preset' in t for t in labels_) and any(it.group.startswith('Set: ') for it in adj.items),
          err, eff, labels_[:3])
    out, err, tr = settings('SM_SUMINAGASHI')
    eff = names(out, 'MIXXER_adj_effects')
    c = envs.ctrl()
    stage_ = [lab for _c, _k, lab in adjust.stage_knobs()]
    check('every knob of a stage, where there were three: Suminagashi\'s %s' % ', '.join(stage_),
          err is None and len(stage_) >= 2 and all(s in eff for s in stage_) and 'Rim light' in stage_ and
          len(stage_) == len([k for k in c.get('mx_knobs', []) if k in c.keys()]), stage_)
    bl = sc.compositing_node_group.nodes.get('MX Bloom')
    bf = [e for t, e in props(out, 'MIXXER_adj_effects') if t == 'Bloom From']
    check('Bloom with where it starts (Bloom From: the glare\'s threshold) beside it',
          len(bf) == 1 and bf[0]['data'] == bl.inputs['Threshold'] and
          eff.index('Bloom From') == eff.index('Bloom') + 1)
    save()

    # ---- the whole picture, where no colour is a knob
    out, err, tr = settings('BN_LAYERS')
    pn = adjust._picture_node(sc)
    s0 = float(pn.inputs['Saturation'].default_value)
    was = (adj.picture, round(float(pn.inputs['Hue'].default_value), 4))
    adj.hue = 90.0
    adj.sat = 1.5
    turned = (round(float(pn.inputs['Hue'].default_value), 4), round(float(pn.inputs['Saturation'].default_value), 4))
    lights = [tuple(adjust._get(it)) for it in adj.items if it.kind == 'LIGHT']
    bpy.ops.mixxer.adjust_reset()
    back = (round(float(pn.inputs['Hue'].default_value), 4), round(float(pn.inputs['Saturation'].default_value), 4))
    labels_ = [e['text'] for e in out if e['kind'] == 'label']
    check('Layered Type, its colours dealt inside it: Hue and Saturation turn the whole picture (the compositor\'s '
          'own node: hue %.2f -> %.2f, saturation %.2f -> %.2f) and Reset puts it back; its lights keep their own '
          'swatches and are not turned twice' % (was[1], turned[0], s0, turned[1]),
          err is None and was == (True, 0.5) and turned == (0.75, round(s0 * 1.5, 4)) and back == (0.5, round(s0, 4))
          and any('whole picture' in t for t in labels_) and not any(it.kind == 'MAT' for it in adj.items) and
          lights == [tuple(it.base) for it in adj.items if it.kind == 'LIGHT'], was, turned, back)
    adj.hue = 120.0
    defaults.apply('MD_ROLLINGHUD', sc)
    pn = adjust._picture_node(sc)
    check('a picture left turned goes back when another preset is put on, and that one\'s colours are its knobs again',
          abs(float(pn.inputs['Hue'].default_value) - 0.5) < 1e-6 and not adj.picture and adj.hue == 0.0 and
          any(it.kind == 'MAT' for it in adj.items))
    out, err, tr = settings('BN_JULIA')
    labels_ = [e['text'] for e in out if e['kind'] == 'label']
    band = next(it for it in adj.items if it.label == 'Light Band')
    was_grey = any('colours are greys' in t for t in labels_)
    adjust._set(band, (0.9, 0.2, 0.1))
    adjust._KEEP.clear()
    out, err2, tr = settings()
    now_grey = any('colours are greys' in t for t in [e['text'] for e in out if e['kind'] == 'label'])
    adjust._set(band, (1.0, 1.0, 1.0))
    adjust._KEEP.clear()
    check('4D Julia, black and white by design: the window says its colours are greys - Hue and Saturation have '
          'nothing to turn - until one of them is given a colour',
          err is None and err2 is None and was_grey and not now_grey and not adj.picture, was_grey, now_grey)
    out, err, tr = settings('FXP_ORB')
    orb = (adj.picture, fxplaylist.has_palette(sc), names(out))
    out2, err2, tr2 = settings('FXP_SPECTRUM')
    roles_ = [lab for _r, lab in fxplaylist.ROLES]
    pal_seen = [t for t in names(out2, quiet=False) if t in roles_]
    pal_fold = [t for t in names(out2, quiet=True) if t in roles_]
    q_spec = sorted(i.split('|')[2] for i in adjust.quiet_ids(sc) if i.startswith('F|pal|'))
    sets_ = [e for e in out2 if e['kind'] == 'op' and e['id'] == 'mixxer.fxp_palette']
    check('FX Playlist: a design with no palette (Orb) is turned as a whole picture - Hue, Saturation - where it had '
          'no setting at all; one with a palette (Spectrum Ring) keeps the colours it paints with (%s) and the %d '
          'sets, a colour it does not paint with (%s) in the fold' % (', '.join(pal_seen), len(sets_),
                                                                     ', '.join(pal_fold) or 'none'),
          err is None and err2 is None and orb[0] and not orb[1] and orb[2][:2] == ['Hue', 'Saturation'] and
          not adj.picture and sorted(pal_seen + pal_fold) == sorted(roles_) and len(pal_seen) >= 1 and
          sorted(r for r, lab in fxplaylist.ROLES if lab in pal_fold) == q_spec and len(sets_) == 12,
          orb, err, err2, pal_seen, pal_fold, q_spec)
    save()

    # ---- a visualizer's inputs: what Blender counts as used
    out, err, tr = settings('DK_RINGRUSH')
    o_ = layers.layer_objects()[0]
    mo = layers.viz_mod(o_)

    def used(nm):
        return bool(adjust._used(mo, layers.input_item(mo, nm)))

    def blender_used(nm):
        return bool(mo.is_input_used(layers.input_item(mo, nm).identifier))

    def has(nm):
        try:
            layers.input_item(mo, nm)
            return True
        except Exception:
            return False
    cand = [nm for nm in adjust.MOTION + adjust.HITS if has(nm)]
    want = [nm for nm in cand if used(nm)]
    eff = [t for t, e in props(out, 'MIXXER_adj_effects') if e['data'].id_data == o_]
    cust = props(out, 'MIXXER_adj_shape_MX_Ring_Tunnel')
    grey0 = sorted(t for t, e in cust if e['grey'])
    check('Ring Rush, Corners at 0: Effects lists the %d of its %d moving and shining inputs that count as it is '
          'set (Blender\'s own answer: not %s); the Tunnel customizer keeps all six, the ones that count for nothing '
          'greyed (%s)' % (len(want), len(cand), ', '.join(nm for nm in cand if nm not in want), ', '.join(grey0)),
          err is None and eff == want and len(want) < len(cand) and len(cust) == 6 and
          grey0 == sorted(nm for nm, _e in cust if not used(nm)) and 'Turn Beats' in grey0, eff, want, grey0)
    gated = sorted(nm for (grp, nm), g in adjust.GATES.items() if grp == mo.node_group.name and g == 'Corners')
    check('the two Blender cannot see (%s: a corner\'s radius and its rise multiply into a turn that is not there) are '
          'greyed by hand while Corners is 0' % ', '.join(gated),
          len(gated) == 2 and all(blender_used(nm) and not used(nm) and nm in grey0 for nm in gated), gated, grey0)
    layers.set_input(mo, 'Corners', 1.0)
    layers.set_input(mo, 'Corner Every (beats)', 4.0)
    bpy.context.view_layer.update()
    adjust._KEEP.clear()
    out, err, tr = settings()
    eff1 = [t for t, e in props(out, 'MIXXER_adj_effects') if e['data'].id_data == o_]
    grey1 = sorted(t for t, e in props(out, 'MIXXER_adj_shape_MX_Ring_Tunnel') if e['grey'])
    check('with Corners up and a corner every four beats the turn\'s length counts: listed under Effects, no longer '
          'greyed in the customizer, and neither are the corner\'s radius and rise', err is None and
          'Turn Beats' in eff1 and 'Turn Beats' not in grey1 and not any(nm in grey1 for nm in gated) and
          eff1 == [nm for nm in cand if used(nm)], eff1, grey1)
    sm_grey = [t for t, e in props(out) if e['grey'] and any(p.startswith('MIXXER_adj_viz_') for p in e['path'])]
    check('Shape & Motion greys what counts for nothing as the rest is set (%d of the Ring Tunnel\'s inputs: the '
          'sleeve\'s cells with no sleeve cells shown, the bones with no bone piles ...)' % len(sm_grey),
          len(sm_grey) >= 5 and all(not used(t) for t in sm_grey), sm_grey[:6])
    save()

    # ---- a colour comes in and goes out without the masters moving
    defaults.apply('MD_ROLLINGHUD', sc)
    mat = adjust._layer_mats(layers.layer_objects()[0])[0]
    hot = mat.node_tree.nodes['MX Hot']
    c_hot = tuple(hot.outputs[0].default_value)[:3]
    adj.hue = 40.0
    acc = next(it for it in adj.items if it.knob == 'MX Accent')
    base_acc = tuple(acc.base)
    cut = [(lk.to_node.name, lk.to_socket.identifier) for lk in hot.outputs[0].links]
    for lk in list(hot.outputs[0].links):
        mat.node_tree.links.remove(lk)
    materials.forget_reach()
    adjust._KEEP.clear()
    stale = adj.sig2 != adjust._soft(sc) and adj.sig == adjust._signature(sc)
    adjust.sync(sc)
    gone = [it.knob for it in adj.items if it.kind == 'MAT']
    kept = (adj.hue, tuple(next(it for it in adj.items if it.knob == 'MX Accent').base) == base_acc)
    for node, sock in cut:
        mat.node_tree.links.new(hot.outputs[0], next(s for s in mat.node_tree.nodes[node].inputs
                                                     if s.identifier == sock))
    materials.forget_reach()
    adjust._KEEP.clear()
    adjust.sync(sc)
    back_ = [it.knob for it in adj.items if it.kind == 'MAT']
    adj.hue = 0.0
    c_back = tuple(hot.outputs[0].default_value)[:3]
    check('a colour that stops counting leaves the list and one that starts joins it without the masters moving '
          '(Hue stays at 40, the other colours keep where they turn from), and the one that joined turns back with '
          'the rest', stale and gone == ['MX Accent'] and kept == (40.0, True) and back_ == ['MX Accent', 'MX Hot'] and
          max(abs(a - b) for a, b in zip(c_hot, c_back)) < 2e-3 and adj.sig2 == adjust._soft(sc),
          stale, gone, kept, back_, c_hot, c_back)
    save()

    # ---- the quiet controls, folded away
    saved_q = dict(adjust_quiet.QUIET)
    try:
        defaults.apply('MD_ROLLINGHUD', sc)
        lay = tuple(o.name for o in layers.layer_objects())
        nm = lay[0][3:]
        adjust_quiet.QUIET['MD_ROLLINGHUD'] = (lay, frozenset({'C|%s|Peaks' % nm, 'E|%s|in:Light Speed' % nm,
                                                                'S|lens'}))
        out, err, tr = settings()
        heads = titles(out)
        q_all = names(out, quiet=True)
        seen_ = names(out, 'MIXXER_adj_colour', quiet=False) + names(out, 'MIXXER_adj_effects', quiet=False)
        qt = sorted(t[0] for t in tr if t[3])
        fold_ok = (err is None and sorted(q_all) == sorted(['%s: Peaks' % nm, 'Light Speed', 'Lens (mm)']) and
                   'Peaks' not in seen_ and 'Light Speed' not in seen_ and 'Lens (mm)' not in seen_ and
                   'Accent' in seen_ and heads.get('MIXXER_adj_quiet_colour') == 'No effect in this preset (1)' and
                   heads.get('MIXXER_adj_quiet_effects') == 'No effect in this preset (2)' and len(qt) == 3 and
                   all(e['closed'] for e in out if e['kind'] == 'section' and e['id'].startswith('MIXXER_adj_quiet_')))
        adjust_quiet.QUIET['MD_ROLLINGHUD'] = (('MX_Something Else',), adjust_quiet.QUIET['MD_ROLLINGHUD'][1])
        other = adjust.quiet_ids(sc)
        check('the controls the audit found quiet in a preset are folded away under their section - No effect in '
              'this preset - closed, not left out, and only while the preset\'s own visualizers are on',
              fold_ok and other == frozenset(), err, q_all, heads)
    finally:
        adjust_quiet.QUIET.clear()
        adjust_quiet.QUIET.update(saved_q)
    bad_q = [(k, i) for k, (lay, ids_) in adjust_quiet.QUIET.items() for i in ids_
             if k not in P or i.split('|')[0] not in 'CESTHFM' or (i[:2] == 'M|' and i not in ('M|glow', 'M|hue'))]
    n_q = sum(len(v[1]) for v in adjust_quiet.QUIET.values())
    check('the list the audit wrote: %d names of %d presets, each preset one of ours, each control named the way '
          'the window names them' % (n_q, len(adjust_quiet.QUIET)),
          not bad_q, bad_q[:4])
    res['info']['quiet'] = {'presets': len(adjust_quiet.QUIET), 'controls': n_q}
    # ---- the masters' two names in the list
    k_g = next((k for k in defaults.ORDER if 'M|glow' in adjust_quiet.QUIET.get(k, ((), ()))[1]), None)
    if k_g is None:
        check('a Glow over all that showed nothing is folded with the rest (none in the list)', True)
    else:
        out, err, tr = settings(k_g)
        seen_ = names(out, 'MIXXER_adj_colour', quiet=False)
        check('%s, where the Glow over all showed nothing (its light is the stage\'s): Hue and Saturation lead its '
              'colours, Glow waits in the fold' % P[k_g][0],
              err is None and seen_[:2] == ['Hue', 'Saturation'] and 'Glow' not in seen_ and
              'Glow' in names(out, 'MIXXER_adj_colour', quiet=True), err, seen_[:5])
    k_h = next((k for k in ('MD_VIDEOSYNTH',) + tuple(defaults.ORDER)
                if 'M|hue' in adjust_quiet.QUIET.get(k, ((), ()))[1]), None)
    if k_h is None:
        check('the whole picture turned where Hue found nothing to turn (none in the list)', True)
    else:
        out, err, tr = settings(k_h)
        pn = adjust._picture_node(sc)
        mats_ = [(it.label, tuple(adjust._get(it))) for it in adj.items if it.kind == 'MAT']
        adj.hue = 90.0
        turned = round(float(pn.inputs['Hue'].default_value), 4)
        same = mats_ == [(it.label, tuple(adjust._get(it))) for it in adj.items if it.kind == 'MAT']
        bpy.ops.mixxer.adjust_reset()
        labels_ = [e['text'] for e in out if e['kind'] == 'label']
        check('%s, where the audit turned the colours listed and its picture, full of colour, stayed as it was: Hue '
              'and Saturation turn the whole picture; its swatches (%s) stay as they are' % (
                  P[k_h][0], ', '.join(l_ for l_, _c in mats_) or 'none'),
              err is None and adj.picture and turned == 0.75 and same and
              abs(float(pn.inputs['Hue'].default_value) - 0.5) < 1e-6 and any('whole picture' in t for t in labels_),
              err, turned, same)
    # ---- a combo made in a set of colours: Its Own is that set
    out, err, tr = settings('FXP_X_HOLE')
    cols = lambda: [tuple(round(float(x), 4) for x in sc['fxp_' + r]) for r, _l in fxplaylist.ROLES]   # noqa: E731
    came = cols()
    fxplaylist.set_palette(sc, 'Solar')
    solar = cols()
    fxplaylist.set_palette(sc, '')
    back = cols()
    ice = [tuple(round(float(x), 4) for x in c) for c in fxplaylist.PALETTES['Ice']]
    check('Black Hole Hall, a combo made in Ice: Its Own brings it back as it came (the audit: it put on the hall\'s '
          'first colours, the ones the combo was made to leave)',
          err is None and came == ice == back and solar != came and str(sc.get('fxp_palette', '')).upper() == 'ICE',
          came, back)

    # ---- sliders that reach their own presets
    def rng(group, name):
        it = next(i for i in groups.ensure(group).interface.items_tree
                  if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.name == name)
        return float(it.min_value), float(it.max_value)
    defaults.apply('MD_ROLLINGHUD', sc)
    lens_ui = bpy.data.objects['MX_CamCtrl'].id_properties_ui('lens').as_dict()
    rs = {'throw': rng('MX LaserKnots', 'Throw'), 'segments': rng('MX WireTangle', 'Segments'),
          'rings': rng('MX RingTunnel', 'Speed (rings per beat)'), 'density': rng('MX PixelSort', 'Density')}
    check('sliders reach the values their own presets are built with (the audit: touching one dropped the preset to '
          'the slider\'s end): the lens 8 to 200 mm, typed 1 to 1000; the laser figures\' Throw down to -15; the '
          'wire panoramas\' 70 Segments; a ring tunnel at 36 rings a beat; the Pixel Sort Hand\'s 26,000 streaks',
          lens_ui['soft_min'] <= 8.0 and lens_ui['soft_max'] >= 200.0 and lens_ui['min'] <= 1.0 and
          lens_ui['max'] >= 1000.0 and rs['throw'][0] <= -15.0 and rs['segments'][1] >= 70 and
          rs['rings'][1] >= 36.0 and rs['density'][1] >= 26000.0, lens_ui, rs)
    save()

    # ---- a sample through all the presets: something to colour, something to shape
    sample = list(defaults.ORDER)[::12] + ['DK_THROAT', 'BN_LAYERS', 'BN_GRADIENT', 'BN_HOLOGRAM', 'FXP_ORB',
                                           'FXP_MATERIALS', 'CC_MEMORYSMEAR']
    sample = [k for k in dict.fromkeys(sample) if k in P and not k.startswith('FXP_SIM_')]
    bad, quiet_wrong, t0 = [], [], time.time()
    for k in sample:
        out, err, tr = settings(k)
        fxp = bool(sc.get('mx_fxp'))
        colour = adj.picture or any(it.kind == 'MAT' for it in adj.items) or (fxp and fxplaylist.has_palette(sc))
        n_set = len(props(out))
        q = adjust.quiet_ids(sc)
        if q:                                   # (what the list names is drawn in the fold, nothing else is)
            in_fold = set(t[0] for t in tr if t[3])
            if not in_fold <= q or len(names(out, quiet=True)) != len([t for t in tr if t[3]]):
                quiet_wrong.append((k, sorted(in_fold - q)[:3]))
        if err or not colour or n_set < 2 or not cls_of['preset_adjust'].poll(bpy.context):
            bad.append((k, err, colour, n_set))
    check('%d presets through the list, one in twelve and the odd ones: each shows its panel, draws its settings, '
          'has a colour to change (its own, its palette, or the whole picture) and at least two settings; its quiet '
          'controls '
          'only in its folds (%.0f s)' % (len(sample), time.time() - t0), not bad and not quiet_wrong and
          len(sample) >= 45, bad[:4], quiet_wrong[:4])
    save()

    # ================================================================== rendered
    if WHAT != 'norender':
        defaults.apply('BN_LAYERS', sc)
        tmp = os.path.join(OUT, 'v55_tmp.png')
        a = frame_px(sc, tmp, FL)
        adj.hue = 120.0
        b = frame_px(sc, tmp, FL)
        bpy.ops.mixxer.adjust_reset()
        c2 = frame_px(sc, tmp, FL)
        d_turn, d_back = float(np.abs(a - b).mean()), float(np.abs(a - c2).mean())
        defaults.apply('FXP_ORB', sc)
        a = frame_px(sc, tmp, FL)
        adj.hue = 120.0
        b = frame_px(sc, tmp, FL)
        d_orb = float(np.abs(a - b).mean())
        bpy.ops.mixxer.adjust_reset()
        check('rendered: the whole-picture Hue changes Layered Type\'s frame (mean change %.4f) and Reset brings it '
              'back (%.6f); the Orb\'s too (%.4f)' % (d_turn, d_back, d_orb),
              d_turn > 0.01 and d_back < 2.5e-4 and d_orb > 0.005, d_turn, d_back, d_orb)
        d_h = {}
        for k in [k for k in defaults.ORDER if 'M|hue' in adjust_quiet.QUIET.get(k, ((), ()))[1]]:
            defaults.apply(k, sc)
            a = frame_px(sc, tmp, FL)
            adj.hue = 120.0
            b = frame_px(sc, tmp, FL)
            bpy.ops.mixxer.adjust_reset()
            d_h[k] = round(float(np.abs(a - b).mean()), 5)
        check('rendered: Hue changes the frame of every preset where the audit had found it turning nothing (%d: %s)'
              % (len(d_h), ', '.join('%s %.3f' % (P[k][0], v) for k, v in d_h.items())),
              all(v > 0.004 for v in d_h.values()), d_h)
        save()

    # ------------------------------------------------------------------ saved with a picture turned, opened again
    defaults.apply('BN_LAYERS', sc)
    sc.mixxer_adj.hue = 60.0
    fp = os.path.join(OUT, 'v55_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    adj = sc.mixxer_adj
    pn = adjust._picture_node(sc)
    out, err = drawn(adjust.draw, bpy.context)
    kept_ = (round(adj.hue, 3), round(float(pn.inputs['Hue'].default_value), 4) if pn is not None else None)
    adj.hue = 0.0
    check('saved with Layered Type\'s picture turned and opened again: still its whole picture the masters turn, '
          'the turn kept (Hue 60), and turned back from there',
          err is None and sc.get('mx_preset') == 'BN_LAYERS' and adj.picture and pn is not None and
          kept_ == (60.0, round(0.5 + 60.0 / 360.0, 4)) and
          abs(float(pn.inputs['Hue'].default_value) - 0.5) < 1e-6 and names(out)[:2] == ['Hue', 'Saturation'],
          err, kept_)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
