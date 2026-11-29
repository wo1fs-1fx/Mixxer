"""Every Look under the section cameras: stills of each Look from its own orbit camera and from a few Machine Shots
put on the song's first drop, for a contact sheet (how flat Looks hold up when the camera moves round them).

Blender -b --factory-startup --python tool_look_survey.py -- <src> <analysis_dir> <out_dir>
        [--looks RIBBONS,TUNNEL,...] [--env MONOLITH] [--palette BLOOD] [--shots O1,O5,A6,A26-1,P1] [--pct 25]
        [--at 2,6,10] [--samples 8] [--fit=0|1]

--fit  Fit Shots to the Look off (0, the shots as reviewed) or on (1, the default for new scenes)

Writes <out_dir>/<look>__<view>__<t>.png and survey.json (what each still shows). Never saves a .blend; the song's
folder is copied first, so the analysis it reads is never written to.
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
OPT = {}
for a in argv[3:]:
    if a.startswith('--'):
        k, _, v = a[2:].partition('=')
        OPT[k] = v
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if not os.path.exists(os.path.join(AD, 'analysis.json')):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', '_shots'),
                    dirs_exist_ok=True)
res = {'stills': [], 'errors': [], 'looks': {}}


def log(*a):
    print('MXSURVEY', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage(OPT.get('palette', 'BLOOD'), info['fps'])
    envs.apply_env(OPT.get('env', 'MONOLITH'))
    looks = [k for k in (OPT.get('looks') or ','.join(layers.LOOKS)).split(',') if k in layers.LOOKS]
    shots = [c for c in (OPT.get('shots') or 'O1,O5,A6,A26-1,P1').split(',') if c]
    at = [float(x) for x in (OPT.get('at') or '2,6,10').split(',')]
    sc.render.resolution_percentage = int(OPT.get('pct', 25))
    sc.render.image_settings.file_format = 'PNG'
    try:
        sc.eevee.taa_render_samples = int(OPT.get('samples', 8))
    except Exception:
        pass
    secs = SCM.song_sections(sc)
    di = next((i for i, s in enumerate(secs) if s.get('label') == 'Drop'), min(1, len(secs) - 1))
    d0, d1 = secs[di]['start'], secs[di]['end']
    log('song', info.get('name'), 'drop section', di, round(d0, 1), round(d1, 1), 'looks', len(looks),
        'shots', shots)

    def still(look, view, t, cam_note=''):
        f = transport.frame_at(sc, min(d1 - 0.05, d0 + t))
        sc.frame_set(f)
        p = os.path.join(OUT, '%s__%s__%02d.png' % (look, view, int(t)))
        sc.render.filepath = p
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        res['stills'].append({'look': look, 'view': view, 't': t, 'frame': f, 'path': os.path.basename(p),
                              'camera': sc.camera.name if sc.camera else '', 'secs': round(time.time() - t0, 2),
                              'note': cam_note})

    st = sc.mixxer_shots
    for look in looks:
        t_look = time.time()
        try:
            SCM.clear(sc)
            layers.apply_look(look)
            envs.apply_camera_hint()
            layers.rewire_all()
            for t in at:
                still(look, 'orbit', t)
            SCM.sync(sc)
            if 'fit' in OPT:
                SCM._GUARD['on'] = True
                try:
                    st.fit_look = OPT['fit'] not in ('0', 'off', 'False')
                finally:
                    SCM._GUARD['on'] = False
            base, heading, size = SCM.fit_subject(sc)
            res['looks'][look] = {'box': [round(v, 2) for v in size], 'head': round(st.box_head, 2),
                                  'band': SCM.look_band(sc, size), 'fit': bool(st.fit_look)}
            for code in shots:
                SCM._GUARD['on'] = True
                try:
                    st.blocks.clear()
                finally:
                    SCM._GUARD['on'] = False
                _s, b0_, b1_ = SCM._section_spans(sc)[di]
                uid_ = SCM.add_block(sc, b0_, b1_, dict(shot=code, lap_auto=True), select_it=False)
                n = SCM.apply(sc, wait=True)
                for t in at:
                    still(look, code, t, SCM.describe(sc, uid_))
            log('look', look, res['looks'][look], '%.1f s' % (time.time() - t_look))
        except Exception:
            res['errors'].append(look + ': ' + traceback.format_exc())
            log('ERROR', look, traceback.format_exc())
        with open(os.path.join(OUT, 'survey.json'), 'w') as fh:
            json.dump(res, fh, indent=1)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'survey.json'), 'w') as fh:
    json.dump(res, fh, indent=1)
log('RESULT %d stills, %d errors' % (len(res['stills']), len(res['errors'])))
