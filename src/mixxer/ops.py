"""Mixxer operators: drop/import audio, re-analyse, looks and layers, palette, play, splitter install. Rendering is
Blender's own (see output.py)."""
import hashlib
import json
import os
import time

import bpy
from bpy.props import CollectionProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import Operator, OperatorFileListElement

from . import bake, jobs, paths
from .engine import roles
from .engine.audio_io import AUDIO_EXTS, NATIVE_EXTS
from .viz import envs, groups, layers, materials, modulate, scene as stage

AFCONVERT_EXTS = ('.mp3', '.m4a', '.aac', '.alac', '.flac', '.caf', '.mp4', '.m4b')
AUDIO_GLOB = ';'.join('*' + e for e in AUDIO_EXTS)


# ------------------------------------------------------------------------------------ helpers
def song_info(scene):
    return bake.song(scene)


def song_range(scene):
    ch = bpy.data.objects.get('MX_DATA_Chan')
    if ch is None:
        return scene.frame_start, scene.frame_end
    s = int(ch.get('mx_start', scene.frame_start))
    return s, s + int(ch.get('mx_frames', 1)) - 1


def _readable(path, scratch):
    """WAV/AIFF/afconvert formats go to the job as they are; anything else (ogg, opus, webm ...) is decoded here
    with Blender's own FFmpeg (aud) into a WAV."""
    ext = os.path.splitext(path)[1].lower()
    if ext in NATIVE_EXTS or ext in AFCONVERT_EXTS:
        return path
    import aud
    os.makedirs(scratch, exist_ok=True)
    out = os.path.join(scratch, os.path.splitext(os.path.basename(path))[0] + '.wav')
    if not os.path.exists(out):
        snd = aud.Sound(path)
        rate, ch = snd.specs
        snd.write(out, rate=int(rate), channels=aud.CHANNELS_STEREO if ch >= 2 else aud.CHANNELS_MONO,
                  format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    return out


def grid_state(scene):
    """The user's tempo / bar 1 / meter choices for the current song (kept across re-analyses)."""
    try:
        return dict(json.loads(scene.get('mixxer_grid', '{}')) or {})
    except Exception:
        return {}


def stemset_spec(st):
    """The stem set the Mixxer panel asks for: {'id': model id} or, for Per stem (Advanced), {'id': custom id,
    'picks': {stem: model}}."""
    from .engine import stemsets
    if st.model != 'CUSTOM':
        return {'id': st.model}
    picks = {'drums': st.pick_drums, 'bass': st.pick_bass, 'vocals': st.pick_vocals}
    if st.pick_guitar != 'NONE':
        picks['guitar'] = st.pick_guitar
    if st.pick_keys != 'NONE':
        picks['piano'] = st.pick_keys
    picks['other'] = st.pick_other
    return {'id': stemsets.custom_id(picks), 'picks': picks}


def song_is_mix(sc):
    """The loaded song came as one file (the full mix): stem sets, Compare Models and the stem models apply."""
    try:
        files = json.loads(sc.get('mixxer_inputs', '[]'))
        rl = json.loads(sc.get('mixxer_roles', '[]'))
    except Exception:
        return False
    used = [r for r in rl if len(r) < 3 or r[2]]
    return len(files) == 1 and (not used or (len(used) == 1 and used[0][1] == 'MIX'))


def song_stemset(sc):
    """The stem set the loaded song uses ({'id', 'picks'?}), or None (a mix or the user's own stems)."""
    sid = sc.get('mixxer_stemset')
    if not sid:
        return None
    if str(sid).startswith('custom_'):
        from .engine import stemsets
        lst = stemsets.read_listing(sc.get('mixxer_dir', ''), sid)
        picks = (lst or {}).get('info', {}).get('picks')
        return {'id': sid, 'picks': picks} if picks else None
    return {'id': sid}


def start_import(context, file_paths, hint_bpm=None, downbeat_time=None, force_mode=None, separate=None,
                 report=None, grid=None, role_map=None, stemset=None, drums_split=None):
    """grid: changes to the tempo settings ({key: value}, None clears a key): hint_bpm, force_bpm, force_mode,
    downbeat_time, beats_per_bar. A new song starts from Mixxer's own detection. role_map: {path: role} chosen in
    the Import Stems dialog (instead of the roles guessed from the names). stemset: the stem set to use ({'id',
    'picks'?, 'compare'?}); None: the same song keeps its set, a new one takes the panel's model. drums_split: Split
    Drums on / off (None: the panel's setting)."""
    sc = context.scene
    st = sc.mixxer
    if jobs.busy(sc):
        if report:
            report({'WARNING'}, 'Mixxer is still working on the last drop')
        return {'CANCELLED'}
    try:                                    # a song replaces live mode (which puts the scene back first)
        from . import live
        live.before_import(sc)
    except Exception as e:
        print('Mixxer: live mode before an import', e)
    from . import ssbridge
    adopt = ssbridge.is_stemsync_scene(sc) or ssbridge.adopting(sc)
    file_paths = [p for p in file_paths if os.path.splitext(p)[1].lower() in AUDIO_EXTS and os.path.isfile(p)]
    if not file_paths:
        if report:
            report({'WARNING'}, 'No audio files in the drop (wav, aiff, mp3, m4a, flac, ogg ...)')
        return {'CANCELLED'}
    try:
        same_song = json.loads(sc.get('mixxer_inputs', '[]')) == file_paths
    except Exception:
        same_song = False
    g = grid_state(sc) if same_song else {}
    if hint_bpm:
        g['hint_bpm'] = hint_bpm
    if downbeat_time is not None:
        g['downbeat_time'] = downbeat_time
    if force_mode:
        g['force_mode'] = force_mode
    for k, v in (grid or {}).items():
        if v is None:
            g.pop(k, None)
        else:
            g[k] = v
    items = roles.assign_roles(file_paths)
    if role_map:
        seen = set()
        for i in items:
            r = role_map.get(i['path'])
            if r:
                i['role'], i['guessed'] = r, False
            i['use'] = i['role'] not in seen          # two files for one stem: the first one is used
            seen.add(i['role'])
        if report and len(seen) < len(items):
            report({'WARNING'}, 'Two files were set to the same stem: only the first one is used')
    used = [i for i in items if i.get('use', True)]
    want_split = st.auto_split if separate is None else separate
    single_mix = len(used) == 1 and used[0]['role'] == 'MIX'
    split = want_split and single_mix
    note = ''
    if split and not paths.splitter_installed():
        split = False
        note = 'Stem splitter not installed: analysing the full mix. '
    cache_root = bpy.path.abspath(st.cache_dir) or paths.DEFAULT_CACHE
    sdir, h = paths.song_dir(cache_root, [i['path'] for i in used])
    scratch = os.path.join(sdir, '_decoded')
    for i in items:
        i['path'] = _readable(i['path'], scratch)
    hint = g.get('hint_bpm') or (st.bpm_hint or None)
    bpb = int(g.get('beats_per_bar') or 4)
    # a StemSync scene keeps its frame rate: the analysis lines up with its keyed channels
    fps = max(1, int(round(sc.render.fps / max(sc.render.fps_base, 1e-6)))) if adopt else int(st.fps)
    if adopt:
        sc[ssbridge.PENDING] = 1
    if stemset is None:
        stemset = (song_stemset(sc) if same_song else None) or stemset_spec(st)
    if drums_split is None:                 # the same song keeps its drums as they are; a new one: the panel's
        drums_split = bool(sc.get('mixxer_drumsplit')) if same_song else st.split_drums
    ds = bool(drums_split)
    opts = {'fps': fps, 'separate': split, 'model': stemset['id'], 'hint_bpm': hint,
            'stemset': stemset, 'drums_split': ds,
            'downbeat_time': g.get('downbeat_time'), 'force_mode': g.get('force_mode'),
            'force_bpm': g.get('force_bpm'), 'beats_per_bar': bpb,
            'song_name': os.path.splitext(os.path.basename(used[0]['path']))[0] if single_mix else None,
            'grid': {k: g[k] for k in ('beats_per_bar', 'map_edits', 'midi') if g.get(k)}}
    overrides = None
    if sc.get('mixxer_overrides_dir') == sdir:
        try:
            overrides = json.loads(sc.get('mixxer_overrides', '{}')) or None
        except Exception:
            overrides = None
    opts['channel_overrides'] = overrides
    ov_key = hashlib.md5(json.dumps(overrides, sort_keys=True).encode()).hexdigest()[:8] if overrides else '-'
    # the tempo map's edits and an imported MIDI tempo map; Beat This! (when installed) is part of the analysis
    map_key = hashlib.md5(json.dumps(opts['grid'], sort_keys=True).encode()).hexdigest()[:8] if opts['grid'] else '-'
    # the stem set (a model id as before, or a custom set) and Split Drums ('+ds', only when on: the keys of songs
    # analysed before stay what they were)
    set_key = (stemset['id'] if split else '-') + ('+ds' if ds else '')
    key = '%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|v%d' % (h, split, set_key, fps, hint,
                                                       opts['downbeat_time'], opts['force_mode'], opts['force_bpm'],
                                                       bpb, ov_key, map_key,
                                                       'bt' if paths.beat_this_installed() else '-', 7)
    sc['mixxer_grid'] = json.dumps(g)
    sc['mixxer_inputs'] = json.dumps(file_paths)
    sc['mixxer_roles'] = json.dumps([[os.path.basename(i['path']), i['role'], i.get('use', True)] for i in items])
    jobs.start_analysis(sc, items, sdir, key, opts, _after_analysis)
    st.status = note + ('Splitting stems and analysing...' if split or ds else 'Analysing...')
    return {'FINISHED'}


def _after_analysis(scene, job, status):
    from . import ssbridge
    st = scene.mixxer
    d = job['meta']['dir']
    t0 = time.time()
    adopt = ssbridge.adopting(scene)
    info, ctrl, data = bake.bake(scene, d, start=1, stems_audible=st.stems_audible, adopt=adopt)
    # the stem set the song uses now and whether its drums are split (the Studio's sets, Split Drums)
    sep_info = info.get('separation') or {}
    scene['mixxer_stemset'] = sep_info.get('set') or (sep_info.get('model') if sep_info else '') or ''
    scene['mixxer_drumsplit'] = bool(info.get('drumsep'))
    try:                                   # Song Scenes follow the new sections and chords
        from . import scenes
        if scenes.cams_on(scene):
            scenes.section_cameras(scene, True)
        if scenes.chords_on(scene):
            scenes.chord_colors(scene, True)
    except Exception as e:
        print('Mixxer song scenes:', e)
    try:                                   # section cameras: the sections' rows and the keys follow the new grid
        from . import sectioncams
        sectioncams.after_song(scene)
    except Exception as e:
        print('Mixxer section cameras:', e)
    try:                                   # Kinetic's colours on the bars and its bars' Start / Frames follow it too
        from . import kinsync
        kinsync.after_song(scene)
    except Exception as e:
        print('Mixxer Kinetic:', e)
    # detection the user tuned for this song (kept with its analysis) stays tuned through later re-analyses
    ov = info.get('channel_overrides') or {}
    if ov:
        scene['mixxer_overrides'] = json.dumps(ov)
        scene['mixxer_overrides_dir'] = d
    try:
        from . import studio
        studio.sync_spec(scene)
    except Exception as e:
        print('Mixxer studio sync:', e)
    try:
        from . import transport
        if scene.mixxer_tx.click:
            transport.ensure_click(scene)
    except Exception as e:
        print('Mixxer click:', e)
    if adopt:
        # a StemSync scene: nothing of Mixxer's stage, Look, camera or render settings; its frame stays put
        if layers.layer_objects():
            groups.ensure_all()
            layers.rewire_all()
        kept = len(ctrl.get('mx_ss_channels', []))
        added = len([n for n in ctrl.get('mx_channels', []) if n not in ctrl.get('mx_ss_channels', [])])
        from .engine.analyze import summary_text
        st.status = 'StemSync scene in the Studio: its %d channels kept, %d added | %s' % (kept, added,
                                                                                          summary_text(info))
        st.progress = 1.0
        print('Mixxer: connected a StemSync scene in %.2f s: %s' % (time.time() - t0, st.status))
        return
    if bpy.data.objects.get('CAM_Mixxer') is None:
        stage.build_stage(st.palette, info['fps'])
    else:
        scene.render.fps = int(info['fps'])
    groups.ensure_all()
    if not layers.layer_objects():
        look = st.auto_look if st.auto_look != 'KEEP' else 'RIBBONS'
        layers.apply_look(look)
    else:
        layers.repair_broken(scene)
    layers.rewire_all()
    try:                                   # the orbit and the set's own bar drivers count the song's bars
        cc = bpy.data.objects.get('MX_CamCtrl')
        if cc is not None:
            stage.pivot_driver(cc)
        envs.relink()
    except Exception as e:
        print('Mixxer bar drivers:', e)
    try:                                   # an orbit preset follows the new beats and sections
        from . import orbits
        orbits.after_song(scene)
    except Exception as e:
        print('Mixxer orbit preset:', e)
    drops = [s for s in info['sections'] if s.get('drop_start')]
    t = drops[0]['start'] + 0.5 if drops else min(30.0, info['duration'] * 0.3)
    scene.frame_set(1 + int(t * info['fps']))
    try:
        from .ui import view_setup
        view_setup(rendered=True, frame_all=True)
    except Exception as e:
        print('Mixxer view setup:', e)
    try:                                   # Blender's own render settings, preset once for the song
        from . import output
        output.preset(scene, info)
    except Exception as e:
        print('Mixxer output preset:', e)
    from .engine.analyze import summary_text
    sep = status.get('result', {}) or {}
    extra = ''
    if sep.get('separation'):
        s = sep['separation']
        dev = {'mps': 'Apple GPU', 'cpu': 'CPU'}.get(s.get('device'), s.get('device') or '?')
        extra = ' | stems: %s%s%s' % (s.get('label') or s.get('model'), (' on %s' % dev) if s.get('device') else '',
                                     ' (reused)' if s.get('reused') else (' in %.0f s' % s['seconds']
                                                                          if s.get('seconds') else ''))
    st.status = summary_text(info) + extra
    st.progress = 1.0
    print('Mixxer: baked in %.2f s: %s' % (time.time() - t0, st.status))


def _active_layer(context):
    objs = layers.layer_objects()
    if not objs:
        return None
    i = min(context.scene.mixxer.active_layer, len(objs) - 1)
    return objs[i]


# ------------------------------------------------------------------------------------ import / drop
class MIXXER_OT_import_audio(Operator):
    """Load a song (or stems) into Mixxer: split, analyse and build the visualizers"""
    bl_idname = 'mixxer.import_audio'
    bl_label = 'Import Audio'
    bl_options = {'REGISTER'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    directory: StringProperty(subtype='DIR_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default=AUDIO_GLOB, options={'HIDDEN'})

    def _paths(self):
        if self.directory and len(self.files):
            return [os.path.join(self.directory, f.name) for f in self.files if f.name]
        if self.filepath:
            return [self.filepath]
        return []

    def invoke(self, context, event):
        if self._paths():
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        return start_import(context, self._paths(), report=self.report)


class MIXXER_OT_import_song(Operator):
    """Import a song (one file, the full mix): Mixxer splits it into stems on the Apple GPU and analyses it"""
    bl_idname = 'mixxer.import_song'
    bl_label = 'Import Song'
    bl_options = {'REGISTER'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default=AUDIO_GLOB, options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def draw(self, context):
        """The file browser's side panel: the stem model for this song (the Mixxer panel's Import Options)."""
        from . import stems_ui
        st = context.scene.mixxer
        L = self.layout
        L.prop(st, 'auto_split', text='Split into stems')
        sub = L.column()
        sub.active = st.auto_split
        stems_ui.draw_picker(sub, context, compare=False)

    def execute(self, context):
        if not self.filepath or not os.path.isfile(self.filepath):
            self.report({'WARNING'}, 'Pick a song (an audio file)')
            return {'CANCELLED'}
        return start_import(context, [self.filepath], report=self.report)


class MIXXER_OT_import_stems(Operator):
    """Import a song's stems: select them all in the file browser (Shift- or Command-click, or A for all), with or
    without the full mix. Then check which stem each file is; the stems are used as they are (no splitting)"""
    bl_idname = 'mixxer.import_stems'
    bl_label = 'Import Stems'
    bl_options = {'REGISTER'}

    directory: StringProperty(subtype='DIR_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default=AUDIO_GLOB, options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        paths_ = [os.path.join(self.directory, f.name) for f in self.files if f.name] if self.directory else []
        paths_ = [p for p in paths_ if os.path.isfile(p) and os.path.splitext(p)[1].lower() in AUDIO_EXTS]
        if not paths_:
            self.report({'WARNING'}, 'Select the stem files (Shift- or Command-click, or A for all)')
            return {'CANCELLED'}
        bpy.ops.mixxer.stem_roles('INVOKE_DEFAULT', paths=json.dumps(paths_))      # the roles dialog
        return {'FINISHED'}


ROLE_ITEMS = [(r, roles.ROLE_LABEL[r], '') for r in roles.ROLES] + \
    [('SKIP', "Don't use", 'Leave this file out')]


class MixxerStemFile(bpy.types.PropertyGroup):
    path: StringProperty()
    role: EnumProperty(name='Stem', items=ROLE_ITEMS, default='OTHER')


class MIXXER_OT_stem_roles(Operator):
    """Which stem is each file? Guessed from the names (Logic's Stem Splitter exports, StemSync names ...); change any
    that are wrong, then import"""
    bl_idname = 'mixxer.stem_roles'
    bl_label = 'Import Stems'
    bl_options = {'INTERNAL'}

    paths: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    items: CollectionProperty(type=MixxerStemFile, options={'SKIP_SAVE'})

    def _fill(self):
        self.items.clear()
        try:
            ps = json.loads(self.paths or '[]')
        except Exception:
            ps = []
        for it in roles.assign_roles(ps):
            x = self.items.add()
            x.path = it['path']
            x.role = it['role'] if it.get('use', True) else 'SKIP'

    def invoke(self, context, event):
        self._fill()
        if not len(self.items):
            return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self, width=460, title='Import Stems',
                                                          confirm_text='Import')

    def draw(self, context):
        L = self.layout
        L.label(text='Which stem is each file? (guessed from the names)', icon='INFO')
        col = L.column(align=True)
        for x in self.items:
            row = col.row(align=True)
            sp = row.split(factor=0.62, align=True)
            sp.label(text=os.path.basename(x.path), icon='FILE_SOUND')
            sp.prop(x, 'role', text='')
        if not any(x.role == 'MIX' for x in self.items):
            L.label(text='No full mix: the stems are summed for the mix', icon='BLANK1')

    def execute(self, context):
        if not len(self.items):
            self._fill()
        sel = [(x.path, x.role) for x in self.items if x.role != 'SKIP']
        if not sel:
            self.report({'WARNING'}, 'Nothing to import: every file is set to Don\'t use')
            return {'CANCELLED'}
        return start_import(context, [p for p, _ in sel], report=self.report, separate=False,
                            role_map=dict(sel))


class MIXXER_FH_audio(bpy.types.FileHandler):
    bl_idname = 'MIXXER_FH_audio'
    bl_label = 'Mixxer: song or stems'
    bl_import_operator = 'mixxer.import_audio'
    bl_file_extensions = ';'.join(AUDIO_EXTS)

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type in ('VIEW_3D', 'PROPERTIES', 'OUTLINER')


class MIXXER_OT_reanalyze(Operator):
    """Analyse the current song again"""
    bl_idname = 'mixxer.reanalyze'
    bl_label = 'Re-analyse'
    action: EnumProperty(items=[('AGAIN', 'Again', 'Same settings'),
                                ('DOUBLE', 'Tempo x2', 'The beat felt half as fast as it is: twice the tempo, a '
                                                       'beat in the middle of every two'),
                                ('HALF', 'Tempo / 2', 'The beat felt twice as fast as it is: half the tempo, every '
                                                      'other beat (bar 1\'s kept)'),
                                ('DOWNBEAT', 'Bar 1 here', 'The current frame is a downbeat'),
                                ('STEADY', 'Steady grid', 'Force a constant tempo'),
                                ('TRACKED', 'Follow tempo', 'Follow tempo changes (live drums)'),
                                ('SET_BPM', 'Set tempo', 'A steady grid at exactly this tempo'),
                                ('ROUND', 'Round tempo', 'Snap the tempo to the nearest whole BPM'),
                                ('NUDGE', 'Nudge tempo', 'Change the tempo by a small step'),
                                ('METER', 'Time signature', 'Beats per bar'),
                                ('RESET', 'Reset grid', 'Forget tempo, bar 1 and time-signature changes'),
                                ('SPLIT', 'Split stems', 'Separate the song into stems now'),
                                ('NOSPLIT', 'Full mix only', 'Analyse the mix without stems'),
                                ('MAP', 'Tempo map', 'Tempo changes and time signatures part by part: the bars '
                                                     'follow the song\'s own downbeats'),
                                ('SEG_BPM', 'Segment tempo', 'Type this part\'s tempo: a steady grid at exactly '
                                                             'that BPM from its first downbeat (about x2 / /2: '
                                                             'double or halve its beats)'),
                                ('SEG_X2', 'Segment x2', 'This part at twice the tempo (twice the beats)'),
                                ('SEG_HALF', 'Segment /2', 'This part at half the tempo (every other beat)'),
                                ('SEG_SIG', 'Segment signature', 'This part\'s time signature'),
                                ('SEG_DELETE', 'Delete segment', 'This part joins the one before'),
                                ('SEG_SPLIT', 'Split segment', 'A new tempo map part from the bar at the playhead'),
                                ('MAP_RESET', 'Undo map edits', 'Back to the tempo map as detected'),
                                ('MIDI_NUDGE', 'Nudge MIDI map', 'Move the imported MIDI tempo map'),
                                ('MIDI_CLEAR', 'Remove MIDI map', 'Back to the detected tempo map'),
                                ('STEMS', 'Use stem set', 'Make this set the song\'s stems (split once, kept): the '
                                                          'analysis and the visualizers follow'),
                                ('COMPARE', 'Compare models', 'Split the song with the models picked under Compare '
                                                              'Models: each becomes a stem set to switch to'),
                                ('DRUMS_ON', 'Split Drums', 'Split the drums stem into kick, snare, toms, hi-hat '
                                                            'and cymbals (DrumSep)'),
                                ('DRUMS_OFF', 'Drums in one stem', 'Back to one drums stem')])
    set_id: StringProperty(name='Stem set', default='')
    bpm: FloatProperty(name='Tempo (BPM)', default=120.0, min=20.0, max=400.0, precision=2)
    delta: FloatProperty(name='Step', default=0.0)
    beats: IntProperty(name='Beats per bar', default=4, min=1, max=16)
    seg: IntProperty(name='Segment', default=0, min=0)
    num: IntProperty(name='Beats', default=4, min=1, max=32)
    den: IntProperty(name='Note value', default=4, min=1, max=32)

    @classmethod
    def description(cls, context, props):
        if props.action == 'NUDGE':
            return 'Tempo %+g BPM (a steady grid)' % props.delta
        if props.action == 'METER':
            return '%d beats per bar' % props.beats
        if props.action == 'SEG_SIG':
            return 'This part in %d/%d' % (props.num, props.den)
        if props.action == 'MIDI_NUDGE':
            return 'Move the MIDI tempo map %+g ms' % (1000.0 * props.delta)
        if props.action == 'STEMS' and props.set_id:
            from . import stems_ui
            from .engine import stemsets
            lst = stemsets.read_listing(context.scene.get('mixxer_dir', ''), props.set_id) if context else None
            if lst:
                s = dict(lst, id=props.set_id)
                r = (lst.get('info') or {}).get('residual_db')
                return 'Use %s: the song\'s stems become this set (split once, kept)%s' % (
                    stems_ui.set_label(s), '' if r is None else '. Its stems add up to the mix within %.0f dB '
                    '(lower = closer; not a quality score)' % r)
        return {'SET_BPM': 'Type an exact tempo: a steady grid at exactly that BPM',
                'ROUND': 'Snap the tempo to the nearest whole BPM (e.g. 81.88 -> 82)',
                'RESET': "Back to Mixxer's own tempo, bar 1 and 4/4 (and the detected tempo map)"}.get(
                    props.action, '') or \
            next((i.description for i in props.bl_rna.properties['action'].enum_items
                  if i.identifier == props.action), '')

    def invoke(self, context, event):
        if self.action == 'SET_BPM' and not self.properties.is_property_set('bpm'):
            b = (song_info(context.scene) or {}).get('beats', {})
            self.bpm = round(float(b.get('bpm', 120.0) or 120.0), 2)
            return context.window_manager.invoke_props_dialog(self, width=260, title='Set Tempo')
        if self.action == 'SEG_BPM' and not self.properties.is_property_set('bpm'):
            tm = (song_info(context.scene) or {}).get('beats', {}).get('tempo_map') or []
            if self.seg < len(tm):
                self.bpm = round(float(tm[self.seg].get('bpm', 120.0)), 2)
            return context.window_manager.invoke_props_dialog(self, width=260, title='Tempo of bar %d' % (
                tm[self.seg]['bar'] if self.seg < len(tm) else 1))
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'bpm')

    def execute(self, context):
        sc = context.scene
        try:
            files = json.loads(sc.get('mixxer_inputs', '[]'))
        except Exception:
            files = []
        if not files:
            self.report({'WARNING'}, 'Drop a song first')
            return {'CANCELLED'}
        info = song_info(sc) or {}
        b = info.get('beats', {})
        bpm = float(b.get('bpm', 0.0) or 0.0)
        from .engine import tempomap
        edits0 = list(grid_state(sc).get('map_edits') or [])
        scale = tempomap.scale_of(edits0)          # x2 / /2 on the whole song so far (1.0: none)
        kw, g = {}, {}
        if self.action in ('DOUBLE', 'HALF') and bpm:
            # v21: exact, in every mode: the beats in use doubled (a beat in the middle of each) or thinned (every
            # other one, bar 1's kept), a tempo map part by part, a tempo you typed too; x2 then /2 takes it off
            # again. (Before: Mixxer tracked the song again near twice / half the tempo, which a song it doesn't
            # hear that way didn't follow.)
            if grid_state(sc).get('midi'):
                self.report({'WARNING'}, 'The MIDI tempo map sets the tempo: remove it first to use x2 / /2')
                return {'CANCELLED'}
            f = 2.0 if self.action == 'DOUBLE' else 0.5
            if not min(tempomap.SCALES) - 1e-9 <= scale * f <= max(tempomap.SCALES) + 1e-9:
                self.report({'WARNING'}, 'The tempo is already at %s what was found: as far as %s goes' % (
                    'x%g' % scale if scale > 1 else '/%g' % (1.0 / scale), 'x2' if f > 1 else '/2'))
                return {'CANCELLED'}
            last = edits0[-1] if edits0 else None
            if last and last.get('op') == 'scale' and abs(float(last.get('f') or 1.0) * f - 1.0) < 1e-9:
                edits0.pop()                       # x2 right after /2 (or the other way round): back as it was
            else:
                edits0.append({'op': 'scale', 'f': f})
            g = {'map_edits': edits0 or None}
        elif self.action == 'DOWNBEAT':
            s, _ = song_range(sc)
            g = {'downbeat_time': (sc.frame_current - s) / float(sc.render.fps)}
        elif self.action == 'STEADY':
            g = {'force_mode': 'STEADY'}
            if bpm:
                g['hint_bpm'] = bpm / scale            # (the tempo as found: x2 / /2 still apply on top)
        elif self.action == 'TRACKED':
            g = {'force_mode': 'TRACKED', 'force_bpm': None}
            if bpm:
                g['hint_bpm'] = bpm / scale
        elif self.action in ('SET_BPM', 'ROUND', 'NUDGE'):
            target = self.bpm if self.action == 'SET_BPM' else \
                float(round(bpm)) if self.action == 'ROUND' else bpm + self.delta
            if target < 20.0 or target > 400.0:
                self.report({'WARNING'}, 'Tempo out of range: %.2f' % target)
                return {'CANCELLED'}
            g = {'force_bpm': round(target, 3), 'force_mode': 'STEADY', 'hint_bpm': round(target, 3)}
            if scale != 1.0:                       # a tempo you type is the tempo: no x2 / /2 on top of it
                rest = [e for e in edits0 if e.get('op') != 'scale']
                g['map_edits'] = rest or None
        elif self.action == 'METER':
            g = {'beats_per_bar': int(self.beats)}
        elif self.action == 'RESET':
            g = {'hint_bpm': None, 'force_bpm': None, 'force_mode': None, 'downbeat_time': None,
                 'beats_per_bar': None, 'map_edits': None, 'midi': None}
        elif self.action == 'MAP':
            g = {'force_mode': 'MAP', 'force_bpm': None}
        elif self.action in ('SEG_BPM', 'SEG_X2', 'SEG_HALF', 'SEG_SIG', 'SEG_DELETE', 'SEG_SPLIT'):
            from . import transport
            tm = b.get('tempo_map') or []
            if self.action == 'SEG_SPLIT':
                edit = {'op': 'split', 'at': round(transport.now_seconds(sc), 4)}
            else:
                if self.seg >= len(tm):
                    self.report({'WARNING'}, 'No such tempo map segment')
                    return {'CANCELLED'}
                e = tm[self.seg]
                edit = {'at': float(e['start'])}
                if self.action == 'SEG_BPM':
                    edit.update(op='bpm', bpm=round(float(self.bpm), 3))
                elif self.action in ('SEG_X2', 'SEG_HALF'):
                    edit.update(op='bpm', bpm=round(float(e['bpm']) * (2.0 if self.action == 'SEG_X2' else 0.5),
                                                    3))
                elif self.action == 'SEG_SIG':
                    edit.update(op='sig', num=int(self.num), den=int(self.den))
                else:
                    if len(tm) < 2:
                        self.report({'WARNING'}, 'The tempo map has only this part')
                        return {'CANCELLED'}
                    edit['op'] = 'delete'
            edits = list(grid_state(sc).get('map_edits') or []) + [edit]
            g = {'map_edits': edits, 'force_mode': 'MAP', 'force_bpm': None}
        elif self.action == 'MAP_RESET':
            g = {'map_edits': None}
        elif self.action in ('MIDI_NUDGE', 'MIDI_CLEAR'):
            mi = grid_state(sc).get('midi')
            if not mi:
                self.report({'WARNING'}, 'No MIDI tempo map imported')
                return {'CANCELLED'}
            if self.action == 'MIDI_CLEAR':
                g = {'midi': None, 'force_mode': None}
            else:
                g = {'midi': dict(mi, offset=round(float(mi.get('offset', 0.0)) + float(self.delta), 4))}
        elif self.action == 'SPLIT':
            kw['separate'] = True
            kw['stemset'] = stemset_spec(sc.mixxer)        # the model picked in the panel now
        elif self.action == 'NOSPLIT':
            kw['separate'] = False
        elif self.action == 'STEMS':
            spec = {'id': self.set_id}
            if self.set_id.startswith('custom_'):
                from .engine import stemsets
                lst = stemsets.read_listing(sc.get('mixxer_dir', ''), self.set_id)
                picks = (lst or {}).get('info', {}).get('picks')
                if not picks:
                    self.report({'WARNING'}, 'That stem set is gone (its files were removed)')
                    return {'CANCELLED'}
                spec['picks'] = picks
            kw['separate'] = True
            kw['stemset'] = spec
        elif self.action == 'COMPARE':
            st = sc.mixxer
            if not song_is_mix(sc):
                self.report({'WARNING'}, 'This song came as stems: Compare Models splits a song file')
                return {'CANCELLED'}
            ms = []
            for m in (st.compare_a, st.compare_b, st.compare_c):
                if m and m != 'NONE' and m not in ms:
                    ms.append(m)
            if len(ms) < 2:
                self.report({'WARNING'}, 'Pick two different models to compare')
                return {'CANCELLED'}
            cur = song_stemset(sc)
            base = cur if cur else {'id': ms[0]}         # the song keeps the set it has (a per-stem one too)
            kw['separate'] = True
            kw['stemset'] = dict(base, compare=ms)
        elif self.action in ('DRUMS_ON', 'DRUMS_OFF'):
            sc.mixxer.split_drums = self.action == 'DRUMS_ON'
            kw['drums_split'] = sc.mixxer.split_drums
        return start_import(context, files, report=self.report, grid=g, **kw)


class MIXXER_OT_import_tempo_map(Operator):
    """Use a MIDI file's tempo and time-signature events as the song's tempo map (Logic: File > Export > Selection
    as MIDI File after Smart Tempo; any DAW or tab program). Its bar 1 lands on the song's first downbeat; nudge it
    in the Track panel"""
    bl_idname = 'mixxer.import_tempo_map'
    bl_label = 'Import Tempo Map (MIDI)'
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.mid;*.midi;*.smf', options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get('mixxer_inputs'))

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        from .engine import tempomap
        sc = context.scene
        try:
            files = json.loads(sc.get('mixxer_inputs', '[]'))
        except Exception:
            files = []
        if not files:
            self.report({'WARNING'}, 'Drop a song first')
            return {'CANCELLED'}
        try:
            m = tempomap.read_midi(bpy.path.abspath(self.filepath))
        except Exception as e:
            self.report({'ERROR'}, 'Not a tempo map: %s' % e)
            return {'CANCELLED'}
        if not m['tempos'] and not m['sigs']:
            self.report({'WARNING'}, 'No tempo or time-signature events in that MIDI file: 120 BPM, 4/4')
        name = os.path.basename(self.filepath)
        g = {'midi': {'map': {'ppq': m['ppq'], 'tempos': [list(x) for x in m['tempos']],
                              'sigs': [list(x) for x in m['sigs']]}, 'offset': 0.0, 'name': name},
             'force_mode': 'MAP', 'force_bpm': None}
        sc.mixxer.status = 'Tempo map from %s: %s' % (name, tempomap.midi_summary(m))
        return start_import(context, files, report=self.report, grid=g)


class MIXXER_OT_install_beats(Operator):
    """Download Beat This! (the neural beat and downbeat tracker, about 80 MB) into Mixxer's own folder: a
    cross-check of the beat grid and bar 1, and the tempo map's downbeats and time signatures"""
    bl_idname = 'mixxer.install_beats'
    bl_label = 'Install Beat This!'

    def execute(self, context):
        def done(sc, job, st):
            sc.mixxer.status = st.get('message', 'Beat This! ready') + \
                ': it runs on the next song you drop (or Re-analyse)'
        jobs.start_install_beats(context.scene, done)
        return {'FINISHED'}


class MIXXER_OT_cancel(Operator):
    """Stop the running Mixxer job"""
    bl_idname = 'mixxer.cancel'
    bl_label = 'Cancel'

    def execute(self, context):
        jobs.cancel_all(context.scene)
        try:                                # (v40: a simulation preset's first bake shows the same progress bar)
            from .viz import fxp_sims
            fxp_sims.cancel(context.scene)
        except Exception as e:
            print('Mixxer cancel: the simulation bake:', e)
        return {'FINISHED'}


class MIXXER_OT_install_splitter(Operator):
    """Download PyTorch, Demucs and Beat This! (about 430 MB) into Mixxer's own folder, so it can split songs into
    stems and find their beats"""
    bl_idname = 'mixxer.install_splitter'
    bl_label = 'Install Stem Splitter'
    models: StringProperty(default='htdemucs,htdemucs_6s')

    def execute(self, context):
        def done(sc, job, st):
            sc.mixxer.status = st.get('message', 'Stem splitter ready')
            if not paths.beat_this_installed():     # one button gets both: Beat This! straight after the splitter
                def beats_done(sc, job, st):
                    sc.mixxer.status = st.get('message', 'Beat This! ready') + \
                        ': it runs on the next song you drop (or Re-analyse)'
                jobs.start_install_beats(sc, beats_done)
        jobs.start_install(context.scene, self.models, done)
        return {'FINISHED'}


# ------------------------------------------------------------------------------------ looks / layers / palette
class MIXXER_OT_apply_look(Operator):
    """Replace the visualizers with a ready-made look"""
    bl_idname = 'mixxer.apply_look'
    bl_label = 'Apply Look'
    bl_options = {'REGISTER', 'UNDO'}
    look: StringProperty()

    def execute(self, context):
        if bpy.data.objects.get('CAM_Mixxer') is None:
            stage.build_stage(context.scene.mixxer.palette, context.scene.render.fps)
        sc = context.scene
        if 'mx_cam_before' in sc.keys():
            del sc['mx_cam_before']       # the Look sets its own framing ...
        from . import scenes
        cams = scenes.cams_on(sc)
        if cams:                          # (Song Scenes: the shots are rebuilt on the new framing)
            scenes.section_cameras(sc, False)
        layers.apply_look(self.look)
        envs.apply_camera_hint()          # ... lowered again if the environment needs the horizon
        from . import orbits
        orbits.after_look(sc)             # an orbit preset goes back on top of the Look's framing
        if cams:
            scenes.section_cameras(sc, True)
        scenes.refresh(sc)
        try:                              # section cameras frame the new visualizers
            from . import sectioncams
            sectioncams.after_look(sc)
        except Exception as e:
            print('Mixxer section cameras after the Look:', e)
        try:                              # (v32: Preset Settings - the colours as the Look made them)
            from . import adjust
            adjust.collect(sc)
        except Exception as e:
            print('Mixxer Look settings:', e)
        sc.mixxer.active_layer = 0
        return {'FINISHED'}


class MIXXER_OT_add_layer(Operator):
    """Add a visualizer layer"""
    bl_idname = 'mixxer.add_layer'
    bl_label = 'Add Visualizer'
    bl_options = {'REGISTER', 'UNDO'}
    style: EnumProperty(items=[(k, v[1], v[2]) for k, v in layers.STYLES.items()])

    def execute(self, context):
        layers.add_layer(self.style, palette=context.scene.mixxer.palette)
        context.scene.mixxer.active_layer = len(layers.layer_objects()) - 1
        return {'FINISHED'}


class MIXXER_OT_remove_layer(Operator):
    """Delete the active visualizer layer"""
    bl_idname = 'mixxer.remove_layer'
    bl_label = 'Remove Visualizer'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        o = _active_layer(context)
        if o:
            layers.remove_layer(o)
            context.scene.mixxer.active_layer = max(0, context.scene.mixxer.active_layer - 1)
        return {'FINISHED'}


class MIXXER_OT_duplicate_layer(Operator):
    """Copy the active visualizer layer (with its own material)"""
    bl_idname = 'mixxer.duplicate_layer'
    bl_label = 'Duplicate Visualizer'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        o = _active_layer(context)
        if not o:
            return {'CANCELLED'}
        n = o.copy()
        n.data = o.data.copy()
        for c in o.users_collection:
            c.objects.link(n)
        m = layers.viz_mod(n)
        mat = layers.get_input(m, 'Material')
        if mat:
            layers.set_input(m, 'Material', mat.copy())
        modulate.reapply(n)
        n.location.y += 1.5
        context.scene.mixxer.active_layer = layers.layer_objects().index(n)
        return {'FINISHED'}


def _surface_kinds():
    from .viz import surfaces
    return [(k, lab, d) for k, lab, d in surfaces.KINDS]


class MIXXER_OT_layer_surface(Operator):
    """What the active visualizer is made of: the house's dark metal, or a surface from the artists' techniques
    (Hologram, Rim Light, Chrome, Embers, Phosphor, Tritone, Halftone, Veil). Its colours, glow and reactions stay"""
    bl_idname = 'mixxer.layer_surface'
    bl_label = 'Surface'
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(name='Surface', items=_surface_kinds())

    def execute(self, context):
        from .viz import surfaces
        o = _active_layer(context)
        m = layers.viz_mod(o) if o else None
        if m is None:
            return {'CANCELLED'}
        try:
            mat = layers.get_input(m, 'Material')
        except Exception:
            mat = None
        if mat is None or mat.get('mx_kind') == 'PYRO' or o.get('mx_style') == 'PYRO':
            return {'CANCELLED'}
        surfaces.swap(mat, self.kind, context.scene.get('mx_palette', 'BLOOD'))
        for lo in layers.layer_objects():  # (rebuilding the nodes dropped their reactions: Glow on the kick, say)
            lm = layers.viz_mod(lo)
            try:
                same = lm is not None and layers.get_input(lm, 'Material') == mat
            except Exception:
                same = False
            if same:
                modulate.reapply(lo)
                lo.update_tag()
        return {'FINISHED'}


def _fx_kinds():
    from .viz import effects
    return [(k, effects.EFFECTS[k][0], '%s (%s)' % (effects.EFFECTS[k][3], effects.EFFECTS[k][1]),
             effects.EFFECTS[k][2], i) for i, k in enumerate(effects.ORDER)]


def _fx_layer(context):
    o = _active_layer(context)
    if o is None or layers.viz_mod(o) is None or o.get('mx_style') == 'PYRO':
        return None
    return o


class MIXXER_OT_layer_fx_add(Operator):
    """Stack this effect on the active visualizer (Ducky 3D's and CGMatter's audio-reactive techniques); it runs
    after what is already on it"""
    bl_idname = 'mixxer.layer_fx_add'
    bl_label = 'Add Effect'
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(name='Effect', items=_fx_kinds())

    @classmethod
    def description(cls, context, props):
        from .viz import effects
        e = effects.EFFECTS.get(props.kind) if props else None
        return '%s (%s)' % (e[3], e[1]) if e else cls.__doc__

    def execute(self, context):
        from .viz import effects
        o = _fx_layer(context)
        if o is None or self.kind not in effects.EFFECTS:
            return {'CANCELLED'}
        m = effects.add(o, self.kind)
        m.show_expanded = True
        for x in effects.fx_mods(o):               # the new one open, the others folded
            if x != m:
                x.show_expanded = False
        return {'FINISHED'}


class MIXXER_OT_layer_fx_remove(Operator):
    """Take this effect off the visualizer"""
    bl_idname = 'mixxer.layer_fx_remove'
    bl_label = 'Remove Effect'
    bl_options = {'REGISTER', 'UNDO'}
    mod: StringProperty()

    def execute(self, context):
        from .viz import effects
        o = _fx_layer(context)
        m = o.modifiers.get(self.mod) if o is not None else None
        if m is None or not effects.is_fx(m):
            return {'CANCELLED'}
        effects.remove(o, m)
        return {'FINISHED'}


class MIXXER_OT_layer_fx_move(Operator):
    """Run this effect earlier or later in the stack (each works on what the ones before it made)"""
    bl_idname = 'mixxer.layer_fx_move'
    bl_label = 'Move Effect'
    bl_options = {'REGISTER', 'UNDO'}
    mod: StringProperty()
    step: IntProperty(default=1)

    def execute(self, context):
        from .viz import effects
        o = _fx_layer(context)
        m = o.modifiers.get(self.mod) if o is not None else None
        if m is None or not effects.is_fx(m):
            return {'CANCELLED'}
        return {'FINISHED'} if effects.move(o, m, self.step) else {'CANCELLED'}


class MIXXER_OT_select_layer(Operator):
    """Make this the layer the sliders edit"""
    bl_idname = 'mixxer.select_layer'
    bl_label = 'Select Layer'
    index: IntProperty()

    def execute(self, context):
        context.scene.mixxer.active_layer = self.index
        objs = layers.layer_objects()
        if 0 <= self.index < len(objs):
            for o in context.selected_objects:
                o.select_set(False)
            try:
                objs[self.index].select_set(True)
                context.view_layer.objects.active = objs[self.index]
            except RuntimeError:
                pass
        return {'FINISHED'}


class MIXXER_OT_palette(Operator):
    """Set the accent colour of every visualizer and the lights"""
    bl_idname = 'mixxer.palette'
    bl_label = 'Accent'
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty()

    def execute(self, context):
        context.scene.mixxer.palette = self.name
        return {'FINISHED'}


def _own_stage(cls, context):
    """Sets and the stage are Mixxer's own scene: a StemSync scene keeps its own world, lights and camera."""
    from . import ssbridge
    if ssbridge.connected(context.scene):
        cls.poll_message_set('A StemSync scene keeps its own set, lights and camera')
        return False
    return True


class MIXXER_OT_build_stage(Operator):
    """Rebuild the stage: fog, floor, lights, camera rig and the post grade"""
    bl_idname = 'mixxer.build_stage'
    bl_label = 'Rebuild Stage'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _own_stage(cls, context)

    def execute(self, context):
        if context.scene.get('mx_rig'):             # (v27: a preset's own light goes; the house stage is rebuilt)
            from .viz import rigs
            rigs.remove()
        stage.build_stage(context.scene.mixxer.palette, context.scene.render.fps)
        layers.rewire_all()
        return {'FINISHED'}


# ------------------------------------------------------------------------------------ environments
class MIXXER_OT_apply_env(Operator):
    """Build this environment around the visualizers"""
    bl_idname = 'mixxer.apply_env'
    bl_label = 'Environment'
    bl_options = {'REGISTER', 'UNDO'}
    env: StringProperty()

    @classmethod
    def poll(cls, context):
        return _own_stage(cls, context)

    @classmethod
    def description(cls, context, props):
        e = envs.ENVS.get(props.env)
        return e[1] if e else 'Build this environment around the visualizers'

    def execute(self, context):
        from . import scenes
        sc = context.scene
        cams = scenes.cams_on(sc)
        if cams:
            scenes.section_cameras(sc, False)
        envs.apply_env(self.env)
        if cams:
            scenes.section_cameras(sc, True)
        scenes.refresh(sc)
        try:                              # section cameras stay under the new set's ceiling (Fit Shots to the Look)
            from . import sectioncams
            sectioncams.after_env(sc)
        except Exception as e:
            print('Mixxer section cameras after the set:', e)
        return {'FINISHED'}


class MIXXER_OT_frame_env(Operator):
    """Lower the camera and lift its aim so more of the environment shows (pick the Look again to undo)"""
    bl_idname = 'mixxer.frame_env'
    bl_label = 'Show More of the Environment'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ctrl = bpy.data.objects.get('MX_CamCtrl')
        if ctrl is None:
            return {'CANCELLED'}
        ctrl['height'] = max(0.6, float(ctrl.get('height', 3.0)) * 0.45)
        ctrl['target_z'] = float(ctrl.get('target_z', 0.0)) + 1.4
        ctrl['radius'] = float(ctrl.get('radius', 12.0)) * 1.1
        ctrl['lens'] = max(20.0, float(ctrl.get('lens', 35.0)) * 0.85)
        ctrl.update_tag()
        context.view_layer.update()
        return {'FINISHED'}


# ------------------------------------------------------------------------------------ audio reactions (modulation)
_MOD_T, _MOD_C = [], []


def _mod_targets(self, context):
    o = _active_layer(context)
    items = [(k, lab, '') for k, lab in modulate.target_items(o)] if o else [('NONE', '-', '')]
    if items != _MOD_T:
        _MOD_T[:] = items
    return _MOD_T


def _mod_channels(self, context):
    items = [(n, n, '') for n in modulate.channel_items()]
    if items != _MOD_C:
        _MOD_C[:] = items
    return _MOD_C


class MIXXER_OT_mod_add(Operator):
    """Make a slider of this layer follow an audio channel (base + amount x channel)"""
    bl_idname = 'mixxer.mod_add'
    bl_label = 'Add Audio Reaction'
    bl_options = {'REGISTER', 'UNDO'}
    target: EnumProperty(name='Slider', items=_mod_targets)
    channel: EnumProperty(name='Follows', items=_mod_channels)

    def invoke(self, context, event):
        if self.properties.is_property_set('target') and self.properties.is_property_set('channel'):
            return self.execute(context)
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        o = _active_layer(context)
        if o is None or self.target == 'NONE':
            return {'CANCELLED'}
        try:
            modulate.add(o, self.target, self.channel)
        except Exception as e:
            self.report({'ERROR'}, 'Could not link %s: %s' % (self.target, e))
            return {'CANCELLED'}
        return {'FINISHED'}


class MIXXER_OT_mod_remove(Operator):
    """Stop this slider following the audio (it keeps its base value)"""
    bl_idname = 'mixxer.mod_remove'
    bl_label = 'Remove Audio Reaction'
    bl_options = {'REGISTER', 'UNDO'}
    id: StringProperty()

    def execute(self, context):
        o = _active_layer(context)
        if o is not None:
            modulate.remove(o, self.id)
        return {'FINISHED'}


class MIXXER_OT_mod_channel(Operator):
    """Change which audio channel drives this slider"""
    bl_idname = 'mixxer.mod_channel'
    bl_label = 'Reaction Channel'
    bl_options = {'REGISTER', 'UNDO'}
    id: StringProperty()
    channel: StringProperty()

    def invoke(self, context, event):
        mid = self.id

        def draw(menu, ctx):
            menu.layout.operator_context = 'EXEC_DEFAULT'
            col = menu.layout.column_flow(columns=2)
            for n in modulate.channel_items():
                op = col.operator('mixxer.mod_channel', text=n)
                op.id, op.channel = mid, n
        context.window_manager.popup_menu(draw, title='Follows')
        return {'FINISHED'}

    def execute(self, context):
        o = _active_layer(context)
        if o is not None and self.channel:
            modulate.set_channel(o, self.id, self.channel)
        return {'FINISHED'}


# ------------------------------------------------------------------------------------ transport
class MIXXER_OT_play(Operator):
    """Play / pause (from the start when at the end)"""
    bl_idname = 'mixxer.play'
    bl_label = 'Play'
    from_start: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        sc = context.scene
        playing = context.screen.is_animation_playing if context.screen else False
        if not playing and (self.from_start or sc.frame_current >= sc.frame_end):
            sc.frame_set(sc.frame_start)
        bpy.ops.screen.animation_play()
        return {'FINISHED'}


class MIXXER_OT_jump(Operator):
    """Jump to this moment"""
    bl_idname = 'mixxer.jump'
    bl_label = 'Jump'
    seconds: FloatProperty()

    def execute(self, context):
        s, _ = song_range(context.scene)
        context.scene.frame_set(s + int(round(self.seconds * context.scene.render.fps)))
        return {'FINISHED'}


class MIXXER_OT_reveal(Operator):
    """Show in Finder"""
    bl_idname = 'mixxer.reveal'
    bl_label = 'Show in Finder'
    path: StringProperty()

    def execute(self, context):
        import subprocess
        p = self.path or context.scene.get('mixxer_dir', '')
        if p and os.path.exists(p):
            subprocess.Popen(['open', '-R', p] if os.path.isfile(p) else ['open', p])
        return {'FINISHED'}


CLASSES = [MixxerStemFile, MIXXER_OT_import_audio, MIXXER_OT_import_song, MIXXER_OT_import_stems,
           MIXXER_OT_stem_roles, MIXXER_FH_audio, MIXXER_OT_reanalyze, MIXXER_OT_import_tempo_map,
           MIXXER_OT_install_beats, MIXXER_OT_cancel, MIXXER_OT_install_splitter, MIXXER_OT_apply_look, MIXXER_OT_add_layer, MIXXER_OT_remove_layer,
           MIXXER_OT_duplicate_layer, MIXXER_OT_layer_surface, MIXXER_OT_layer_fx_add,
           MIXXER_OT_layer_fx_remove, MIXXER_OT_layer_fx_move, MIXXER_OT_select_layer, MIXXER_OT_palette,
           MIXXER_OT_build_stage,
           MIXXER_OT_apply_env, MIXXER_OT_frame_env, MIXXER_OT_mod_add, MIXXER_OT_mod_remove, MIXXER_OT_mod_channel,
           MIXXER_OT_play, MIXXER_OT_jump, MIXXER_OT_reveal]
