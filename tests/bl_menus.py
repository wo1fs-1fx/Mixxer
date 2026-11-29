"""Background test: rebuilding Mixxer's node groups (a newer GROUP_VERSION, as when a new Mixxer opens an older
file or its own startup scene) keeps every visualizer's menu choices, and a file whose menus already match nothing
gets repaired. Renders one frame before and after the rebuild: the same picture. The test scene uses every group
(v26: its eight Looks' and every new set's pieces too; v27: the new Looks', the new sets' pieces and the rigs' dust).

Blender -b --factory-startup --python bl_menus.py -- <src> <analysis_dir> <out_dir>
"""
import json
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXMENU', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def menus():
    from mixxer.viz import groups
    out = {}
    for name in groups.BUILDERS:
        t = bpy.data.node_groups.get(name)
        if t is None:
            continue
        for o, m in groups._users(t):
            for it in groups._menus(t):
                out[(o.name, it.name)] = groups._menu_value(m, it.identifier)
    return out


def render(name):
    p = os.path.join(OUT, name + '.png')
    bpy.context.scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(-1, 4)[:, :3]


try:
    import mixxer
    mixxer.register()
    from mixxer import bake
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('DUO')                      # scope ribbons reading Drums / Bass, reacting to Kick / Bass
    layers.apply_look('ORB', replace=False)       # spectrum ring + orb
    layers.apply_look('STEREO', replace=False)    # goniometer (XY)
    layers.add_layer('SPLINE', 'Logo')            # v7: the Logo / Spline and Pyro & Smoke groups (not in a Look)
    layers.add_layer('PYRO', 'Pyro')
    from mixxer.viz import balls                  # v11: MX Balls (a visualizer as balls, after its own modifier)
    balls.set_balls(layers.layer_objects()[0], True, motion='Scatter', react='Kick')
    for st in ('COMETS', 'GLYPHS', 'SIGIL', 'THORNS', 'CANDLES'):   # v23: the artists' visualizers
        layers.add_layer(st)
    from mixxer.viz import looks_v26              # v26: the patterns, tunnels and repeats
    for st in looks_v26.NEW:
        layers.add_layer(st)
    from mixxer.viz import looks_v27a, looks_v27b, looks_v27c, looks_v27d     # v27: the Looks from the skills
    for st in looks_v27a.NEW + looks_v27b.NEW + looks_v27c.NEW + looks_v27d.NEW:
        layers.add_layer(st)
    from mixxer.viz import looks_v28a, looks_v28b, looks_v28c                  # v28: Ducky 3D's single techniques
    for st in looks_v28a.NEW + looks_v28b.NEW + looks_v28c.NEW:
        layers.add_layer(st)
    from mixxer.viz import looks_v29a, looks_v29b, looks_v29c    # v29: tunnels, lights from within, the Glitch kinds
    for st in looks_v28b.NEW29 + looks_v29a.NEW + looks_v29b.NEW + looks_v29c.NEW:
        layers.add_layer(st)
    from mixxer.viz import looks_v30              # v30: more of Ducky 3D's tutorials (HUD, cables, isolines)
    for st in looks_v30.NEW:
        layers.add_layer(st)
    from mixxer.viz import looks_v31              # v31: his wavy tiles (the Isoline Tunnel: a v30 kind)
    for st in looks_v31.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v32              # v32: his crackle plates and shard rings (the fusions: older kinds)
    for st in looks_v32.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v33              # v33: the round-6 variants, wo1fs' places, the artists (both waves)
    for st in looks_v33.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v34              # v34: the Corona Tunnel and the Radar Scope
    for st in looks_v34.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v35              # v35: the artists studied least (Neb Motion, Cinematic Cookie ...)
    for st in looks_v35.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v36              # v36: Cinematic Cookie's shots
    for st in looks_v36.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v37              # v37: Bad Normals' shots, and Cloud Light
    for st in looks_v37.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import looks_v38              # v38: the fractal tiles, the hologram corners
    for st in looks_v38.NEW:
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('HOPF_CORONA', 'GUILLOCHE_DIAL'):  # v43: the Fusion Blends' two new kinds (their Looks reuse the rest)
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('STEP_CITY', 'ORRERY', 'INK_POOL', 'WINGS'):   # v44: the Song Machines' four new kinds
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('FERRO', 'STEM_RIVER', 'VOICE_BRUSH', 'SOUND_KNOTS', 'PHYLLO'):   # v45: five more
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('WAVE_TUNNEL', 'LASER_KNOTS', 'CHLADNI', 'TESLA', 'FERRO_SPHERE', 'GALAXY', 'HORIZON',
               'KINETIC_RAIN'):                                                   # v46: eight more
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('PENDULUM_WAVE', 'PIPE_DREAM', 'BEAT_CUBE', 'SPEAKER_WALL'):  # v47: four more
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('FLIP_WALL', 'RIPPLE_TANK', 'HARMONOGRAPH', 'IRIS_WALL', 'GIMBAL'):  # v48: five more
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('CLOCKWORK', 'PRESS_LINE', 'STRANDBEEST', 'MUSIC_BOX', 'WAVE_MACHINE'):  # v49: five more
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('CLONER', 'SCREEN'):                                                 # v50: the two modules
        if st in layers.STYLES:
            layers.add_layer(st)
    for st in ('CHAOS', 'AUTOMATON'):                                               # v54: two more modules
        if st in layers.STYLES:
            layers.add_layer(st)
    from mixxer.viz import effects                # v24: the Visualizer Effects, spread over the visualizers
    hosts = [o for o in layers.layer_objects() if o.get('mx_style') not in ('PYRO', 'SPLINE')]
    for i, k in enumerate(effects.ORDER):
        effects.add(hosts[i % len(hosts)], k)
    from mixxer.viz import envs, envs_art, materials
    envs.apply_env('BLOCKS')                      # v23: a set's geometry-node piece (MX Env Blocks) ...
    envs_art._gn_piece('MX Env Embers', 'Embers', materials.viz_material('MX_TestEmbers'), style='ENV_EMBERS')
    from mixxer.viz import groups_sets_v26a, groups_sets_v26b      # v26: a piece of every new set's
    for i, gname in enumerate(list(groups_sets_v26a.BUILDERS) + list(groups_sets_v26b.BUILDERS)):
        envs_art._gn_piece(gname, 'T26_%d' % i, materials.viz_material('MX_Test26_%d' % i), style='ENV_V26')
    from mixxer.viz import groups_rigs, groups_sets_v27     # v27: the new sets' pieces and the rigs' dust
    for i, gname in enumerate(list(groups_sets_v27.BUILDERS) + list(groups_rigs.BUILDERS)):
        if any(it.name == 'Chan Data' for it in groups._inputs(groups.ensure(gname))):
            envs_art._gn_piece(gname, 'T27_%d' % i, materials.viz_material('MX_Test27_%d' % i), style='ENV_V27')
            continue
        o = bpy.data.objects.new('MX_Env_T27_%d' % i, bpy.data.meshes.new('MX_Env_T27_%d' % i))   # (the storm's
        envs._link(o)                                     # rain and bolt: no song data, the set's drivers move them)
        o['mx_style'] = 'ENV_V27'
        mod = o.modifiers.new('Mixxer', 'NODES')
        mod.node_group = groups.ensure(gname)
        layers.set_input(mod, 'Material', materials.viz_material('MX_Test27_%d' % i))

    def pieces():                                 # ... and the embers (Candle Crypt's)
        return [o for o in envs.env_objects() if o.get('mx_style')]
    used = {m.node_group.name for o in layers.layer_objects() + pieces() for m in o.modifiers if m.type == 'NODES'}
    check('the test scene uses every visualizer group', used >= set(groups.BUILDERS), sorted(used))
    before = menus()
    check('... and every menu holds a choice', before and all(before.values()), before)
    sc.render.resolution_percentage = 20
    sc.eevee.taa_render_samples = 4
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('label') == 'Drop'), None)
    sc.frame_set(sc.frame_start + int(((drop['start'] + 3.0) if drop else 40.0) * info['fps']))
    a0 = render('before')
    # ---------------------------------------------------------------- an older version: rebuilt, choices kept
    for name in groups.BUILDERS:
        bpy.data.node_groups[name]['mx_version'] = groups._version(name) - 1     # each group has its own version
    groups.ensure_all()
    after = menus()
    check('rebuilt groups (newer version): every visualizer keeps its menu choices', after == before,
          {k: (before.get(k), after.get(k)) for k in set(before) | set(after) if before.get(k) != after.get(k)})
    check('... the groups are the new version', all(bpy.data.node_groups[n].get('mx_version') == groups._version(n)
                                                    for n in groups.BUILDERS))
    a1 = render('after_rebuild')
    diff = float(np.abs(a1 - a0).mean())
    check('... and the picture is the same', diff < 0.01 and float(a1.mean()) > 0.2 * float(a0.mean()),
          round(diff, 4), round(float(a0.mean()), 4), round(float(a1.mean()), 4))
    # ---------------------------------------------------------------- a file an older build emptied
    sc['mx_look'] = 'DUO'
    for name in groups.BUILDERS:
        groups.BUILDERS[name]()                   # the old way: rebuilt without carrying the inputs over
    broken = menus()
    check('(the old way empties them: this is what the startup scene hit)', not any(broken.values()) and
          len(layers.broken_layers()) == len(layers.layer_objects()) + len(pieces()),
          sum(1 for v in broken.values() if v), len(layers.broken_layers()))
    n = layers.repair_broken(sc)
    fixed = menus()
    check('repair: emptied visualizers are rebuilt (the Look again)', n > 0 and fixed and all(fixed.values()) and
          not layers.broken_layers(), n, len(fixed))
    a2 = render('after_repair')
    check('... and the visualizers show again', float(a2.mean()) > 0.1 * float(a0.mean()),
          round(float(a2.mean()), 4), round(float(a0.mean()), 4))
    # ---------------------------------------------------------------- menus alone matching nothing
    o = layers.layer_objects()[0]
    m = layers.viz_mod(o)
    ident = groups._menus(m.node_group)[0].identifier      # (a string: the old tree is about to be freed)
    t2 = groups.BUILDERS[m.node_group.name]
    vals = {i.name: groups._get(m, i.identifier) for i in groups._inputs(m.node_group) if
            i.socket_type != 'NodeSocketMenu'}
    t2()                                          # rebuilt: everything zeroed ...
    m = layers.viz_mod(o)
    for i in groups._inputs(m.node_group):        # ... the values put back by hand, the menus left broken
        if i.name in vals and vals[i.name] is not None:
            try:
                getattr(m.properties.inputs, i.identifier).value = vals[i.name]
            except Exception:
                pass
    check('(menus matching nothing)', not groups._menu_value(m, ident))
    groups.repair_menus()
    check('repair: a menu matching nothing gets its first choice', bool(groups._menu_value(m, ident)),
          groups._menu_value(m, ident))
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
