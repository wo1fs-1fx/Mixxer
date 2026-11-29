"""v27: Mixxer's default presets, by artist (defaults.py builds them), redone from the artists' skills only. Each
names the Look, the set, the effects, the accent, the camera and the grade that make it, and its artist's rig - the
light, world, haze, ground and grade the artist uses (viz/rigs_list.py), with Mixxer's house stage off. Every piece is
one of the skills' techniques: the v26, v27 and v28 Looks, sets, Visualizer Effects, Surfaces and Visual FX; none of
the older Mixxer Looks, sets or chains. See defaults.py for what a spec holds.

v28 (the user's review: "more like this where it takes the effect and binds it to the music"): Ducky 3D's presets
are one technique each - the Look alone in his light, no set, no effects, no Visual FX - with the music wired into
the technique itself; Cable Throat is the set alone, its glowing cables carrying the waveform. Twist Frames, Hex Sun,
Spark Orb and Storm Rings are gone; Monitor Room is just the cube, Temple Hall just its floor, Grave Rows without the
headstones, and the Blood Moon has a preset of its own beside the Paleblood Skyline.
"""
import math

from .defaults import preset

# ------------------------------------------------------------------------------------ Bad Normals
# (v37: "can u do the same thing but with these bad normal presets" - each of his kit's shots its own audio-reactive
# preset: his 3D kaleidoscope's cities and monkey rosettes, his 4D Julia, his SDF morph, ...)
BN_GREY = ('BN_VFX', {'key_W': 1600.0, 'world': '#404040'})
TOP_DOWN = {'mode': 0, 'radius': 0.8, 'height': 12.0, 'target_z': 0.0, 'lens': 50.0, 'orbit_range': 0.0,
            'drift': 0.0}
preset('BN_HEXCITY', 'Hex City', 'Bad Normals', 'MOD_MIRROR',
       'His 3D kaleidoscope city seen from straight above: stone blocks and onion-domed towers copied six times round '
       'the middle, each copy cut to its wedge, so the streets join into a hexagon rosette - the city flowing out '
       'through the wedges on the beat so it blooms, the rosette turning a step on each beat, every block\'s windows '
       'lit by its band, the kick pulsing it',
       look='KALEIDO_CITY', env='VOID', palette='STEEL', cam=TOP_DOWN, rig=BN_GREY)
preset('BN_FOLDCROWN', 'Folded Crown', 'Bad Normals', 'MOD_MIRROR',
       'His kaleidoscope city folded hard: the master tipped up on its tangent axis so the towers lean out of every '
       'wedge into a crown, the bass folding it further, blooming outward on the beat, the windows lit by the bands',
       look='KALEIDO_CITY', env='VOID', palette='STEEL',
       layers={'Fold': 0.9, 'Push': 0.4, 'Bass Fold': 0.35, 'Towers': 0.35},
       cam={'mode': 0, 'radius': 6.0, 'height': 9.0, 'target_z': 0.0, 'lens': 40.0, 'orbit_range': 40.0,
            'bars_per_orbit': 16.0}, rig=BN_GREY)
preset('BN_FLATMANDALA', 'Flat Mandala', 'Bad Normals', 'MOD_MIRROR',
       'His kaleidoscope city flat on the ground in twelve wedges: a fine mandala of rooftops and gilded domes from '
       'straight above, flowing out from its heart on the beat, turning a step on each, the windows lit by the bands',
       look='KALEIDO_CITY', env='VOID', palette='STEEL',
       layers={'Copies': 12, 'Fold': 0.0, 'Height': 0.5, 'Blocks': 500, 'Beat Turn': 0.5}, cam=TOP_DOWN, rig=BN_GREY)
preset('BN_STONEHEX', 'Stone Hexagon', 'Bad Normals', 'MOD_MIRROR',
       'His stone hexagon: the city in his three stones - dark, warm grey, chalk - with every window dark, six '
       'wedges from high above like a carved seal, flowing out on the beat, the kick pulsing it',
       look='KALEIDO_CITY', env='VOID', palette='STEEL',
       layers={'Windows': 0.0, 'Fold': 0.0, 'Push': 0.0, 'Towers': 0.15},
       cam=dict(TOP_DOWN, height=16.0, lens=60.0), rig=BN_GREY)
preset('BN_PENTAGON', 'Monkey Pentagon', 'Bad Normals', 'MONKEY',
       'His monkey kaleidoscope in five, as his frame has it: one smooth white monkey a little out from the middle, '
       'the back of its head cut into a wedge and copied five times round, so it closes into a compact puffy rosette '
       'of five clean lobes - turning a step on each beat, pulsing on the kick (a model of yours: Your Object, or drop '
       'a 3D file)',
       look='KALEIDO_CITY', env='VOID', palette='STEEL',
       # (v38 build: round 11's "maybe something is off" was two things - the copies cut out of the other wedges
       # still cast their shadows (jagged dark rays: fixed in the surface) and the bass fold rolled the monkey about
       # the wedge's own axis, so the wedges no longer matched at their seams (now 0: a monkey facing along the
       # wedge is mirror-symmetric about it, so neighbouring wedges meet exactly); set a little out from the middle
       # each wedge holds the top of a head - his five lobes)
       layers={'Pieces': 1, 'Copies': 5, 'Monkeys': 1, 'Monkey Size': 1.3, 'Monkey From': 0.25, 'Face Up': 0.0,
               'Monkey Turn': -math.pi / 2.0, 'Random Turn': 0.0, 'Smooth Piece': 1, 'Spin': 0.0, 'Fold': 0.0,
               'Push': 0.0, 'Bass Fold': 0.0, 'Kick Pulse': 0.06},
       mat={'*': {'MX Accent': '#f2f2f2'}},
       cam=dict(TOP_DOWN, height=13.0), rig=BN_GREY)
preset('BN_OCTAGON', 'Monkey Octagon', 'Bad Normals', 'MONKEY',
       'His monkey fractal in eight: monkeys spun 171 degrees about their tangent and pushed out, copied eight times '
       'into an octagon of white faces, the bass folding them on, the rosette turning on the beat (a model of yours: '
       'Your Object)',
       look='KALEIDO_CITY', env='VOID', palette='STEEL',
       layers={'Pieces': 1, 'Copies': 8, 'Monkeys': 4, 'Monkey Size': 0.65, 'Fold': 2.98, 'Push': 0.4, 'Spin': 0.0,
               'Bass Fold': 0.3},
       cam=dict(TOP_DOWN, height=13.0), rig=BN_GREY)
preset('BN_JULIA', '4D Julia', 'Bad Normals', 'OUTLINER_OB_META',
       'His 4D quaternion Julia fractal (c = 0, 0.73, 0; nine iterations) in his AO bands, black and white on his grey '
       'world under his one point light: the constant drifting round a slow loop and pushed by the bass so the set '
       'morphs, the slice sliding through the 4th dimension on the beat, the kick swelling it',
       look='JULIA_4D', env='VOID', palette='STEEL',
       # (v38 build: as his frame - about half of it white, the open faces of its rings, the hollows black, and finer
       # rings from a finer grid; the band was cut so high that most of it went black)
       layers={'Resolution': 152},
       mat={'*': {'MX Band': 0.65}},
       rig=('BN_VFX', {'key_W': 3500.0, 'world': '#404040', 'ambient': ('#404040', 5.0)}))
preset('BN_MORPH', 'Morph Anything', 'Bad Normals', 'MOD_REMESH',
       'His "morph anything into anything": Suzanne melting into a raised hand and back every four bars through their '
       'distance fields - his marble on the hand, his bronze metal on the monkey, mixed where they meet - the kick '
       'puffing it out, the bass wobbling its skin, on his charcoal studio floor under three soft lights (any two '
       'objects of yours: Shape A and B)',
       look='SDF_MORPH', env='VOID', palette='STEEL',
       rig=('BN_STUDIO', {'world': '#121214', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': 0.0,
                          'areas': ({'name': 'Key', 'color': '#fff6ee', 'W': 2000.0, 'az': -40.0, 'el': 35.0,
                                     'dist': 6.0, 'size': 5.0, 'ch': 'kick', 'rest': 0.85, 'react': 0.3},
                                    {'name': 'Rim', 'color': '#dfe8ff', 'W': 1100.0, 'az': 150.0, 'el': 30.0,
                                     'dist': 5.0, 'size': 3.5},
                                    {'name': 'Fill', 'color': '#ffffff', 'W': 350.0, 'az': 70.0, 'el': 10.0,
                                     'dist': 6.0, 'size': 5.5}),
                          'ground': True, 'ground_color': '#101012', 'ground_rough': 0.6, 'floor': -0.35}))
MOGRAPH = ('BN_STUDIO', {'world': '#000000', 'view': 'Khronos PBR Neutral', 'look': 'None', 'exposure': 0.0,
                         'bloom': 0.35, 'threshold': 0.9, 'vignette': 0.15, 'grain': 0.03})
preset('BN_LAYERS', 'Layered Type', 'Bad Normals', 'OUTLINER_OB_FONT',
       'His layered type from straight above, as his frame has it: 5 over 2, on sixty-five copies of itself, each a '
       'little lower and a good deal bigger, so the type wears bands of colour out past the edges of the frame '
       '- every kick a ripple running out through the bands, the bass spreading them, each band glowing with its '
       'part of the spectrum, on his charcoal under two soft lights (type your own: Text; a new line stacks it)',
       look='LAYERED_TYPE', env='VOID', palette='STEEL',
       # (v38 build: as his frame - the two lines set so close the 2 touches the 5, every copy grown round the
       # middle of the pair, so the bands close all round it in chevrons; grown round each line's own middle instead
       # (Per Line 1) the open side of the 2 left a wedge of bare floor, and the sliver where the two lines' letters
       # do not quite meet ran out through every copy as a seam until a diamond bridged it - Bridge - its points
       # closing the copies in his chevrons at both sides)
       layers={'Text': '5\n2', 'Size': 0.9, 'Line Spacing': 0.4, 'Per Line': 0.0, 'Bridge': 1.0, 'Layers': 65,
               'Step': 0.012, 'Spread': 12.0,
               'Open': 1.0, 'Bass Open': 0.0, 'Kick Open': 0.0, 'Kick Ripple': 1.0, 'Ripple Delay': 0.5,
               'Bass Spread': 0.25, 'Wiggle': 0.03},
       cam={'height': 18.0, 'lens': 200.0},
       rig=('BN_STUDIO', {'world': '#3f3f42', 'view': 'Khronos PBR Neutral', 'look': 'None', 'exposure': 0.0,
                          'areas': ({'name': 'Key', 'color': '#fffcf6', 'W': 140.0, 'az': -45.0, 'el': 55.0,
                                     'dist': 5.0, 'size': 2.5, 'ch': 'kick', 'rest': 0.9, 'react': 0.25},
                                    {'name': 'Fill', 'color': '#ffffff', 'W': 15.0, 'az': 135.0, 'el': 40.0,
                                     'dist': 5.0, 'size': 3.0}),
                          'bloom': 0.15, 'vignette': 0.2, 'grain': 0.03}))
preset('BN_TEXTTRAIL', 'Text Trails', 'Bad Normals', 'OUTLINER_OB_FONT',
       'His text trails: COOL flying round a figure of eight, each letter on a trail of copies of itself round his '
       'rainbow - blue at the tail, red at the head, the letter white - fading out behind, stepping on with the beat, '
       'the bass drawing the trails out, the kick popping the heads, on black (type your own: Text)',
       look='TEXT_TRAIL', env='VOID', palette='STEEL', rig=MOGRAPH)
preset('BN_GRADIENT', 'Gradient Capsules', 'Bad Normals', 'MESH_CAPSULE',
       'His 2D-looking gradient art, cleaner and in white light: eight columns of fat glossy capsules, two end to '
       'end, each a gradient of his colours - navy to maroon, blue to violet, green to blue, coral to peach - bent '
       'round its curve, filling the frame from straight above, a soft white key catching their clear coats and '
       'laying their shadows on a pale floor; each column\'s seam sliding with its band, the kick nudging them',
       look='GRADIENT_ART', env='VOID', palette='STEEL',
       layers={'Radius': 0.5, 'Gap': 0.06, 'Length': 7.5, 'Band Slide': 0.5, 'Kick Shove': 0.15, 'Drift': 0.0,
               'Rest': 1.0, 'Hit Glow': 0.3, 'Band Glow': 0.3},
       mat={'*': {'MX Lit': 1.0, 'MX Glow': 0.18, 'MX Roughness': 0.32}},
       cam={'height': 11.0},
       rig=('BN_STUDIO', {'world': '#e4e4e8', 'reflect': ('#f4f4f6', 1.0), 'ambient': ('#a2a2a8', 1.0),
                          'view': 'Khronos PBR Neutral', 'look': 'None', 'exposure': 0.0,
                          'areas': ({'name': 'Key', 'color': '#ffffff', 'W': 240.0, 'az': -35.0, 'el': 62.0,
                                     'dist': 7.0, 'size': 5.0, 'ch': 'kick', 'rest': 0.95, 'react': 0.12},
                                    {'name': 'Fill', 'color': '#f2f4ff', 'W': 70.0, 'az': 145.0, 'el': 50.0,
                                     'dist': 7.0, 'size': 6.0}),
                          'ground': True, 'ground_color': '#f2f2f4', 'ground_rough': 0.7, 'floor': -0.52,
                          'bloom': 0.06, 'threshold': 1.0, 'vignette': 0.0, 'grain': 0.0}))
# (v38: Glass Flower dropped in round 11 - its Look stays)
preset('BN_HOLOGRAM', 'Projector Hologram', 'Bad Normals', 'IMAGE_DATA',
       'His projector hologram from the side: his synthwave poster thrown from a dark projector through the air as '
       'slices of purple and pink light, growing down the beam, scan bands running down it, glitching sideways and '
       'splitting red and blue on the snare, flickering on the kick, over a dark floor; the lens dark, the beam '
       'easing in out of it (any picture of yours: Your Picture)',
       look='HOLO_PROJECTOR', env='VOID', palette='STEEL',
       layers={'Lens Glow': 0.0, 'Near Fade': 1.0},
       rig=('BN_STUDIO', {'world': '#000000', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': 0.0,
                          'ground': True, 'ground_color': '#160e16', 'ground_rough': 0.35, 'floor': -1.4,
                          'bloom': 0.5, 'threshold': 0.8, 'vignette': 0.3, 'grain': 0.08}))
preset('BN_SHOCKWAVE', 'Volumetric Shockwave', 'Bad Normals', 'MESH_UVSPHERE',
       'His volumetric shockwave, as his frame has it: one dome of twisted smoky light swelling out over a dark '
       'square in the black - periwinkle body, a bright peach rim along the ground, wisps over its top - a new one '
       'every two beats, as strong as the kick that launched it, the bass twisting it further',
       look='SHOCK_VOLUME', env='VOID', palette='STEEL',
       layers={'Waves': 1, 'Speed (beats)': 2.0, 'Min Strength': 0.6, 'Rest': 0.9, 'Hit Glow': 2.0},
       mat={'*': {'MX Glow': 1.6, 'MX Rim Glow': 2.6}},
       rig=('BN_STUDIO', {'world': '#000000', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': 0.0,
                          'ambient': ('#2e2e30', 1.0), 'ground': True, 'ground_color': '#8a8a8a', 'ground_rough': 0.55,
                          'ground_size': 7.0, 'ground_center': (0.0, 0.0), 'floor': -0.01,
                          'points': ({'name': 'DomeGlow', 'color': '#a9c2ff', 'W': 160.0, 'at': (0.0, 0.0, 0.35),
                                      'radius': 0.8, 'ch': 'kick', 'rest': 0.7, 'react': 0.8},),
                          'bloom': 0.5, 'threshold': 0.8, 'vignette': 0.3, 'grain': 0.06}))
preset('BN_SYMBIOTE', 'Symbiote', 'Bad Normals', 'MOD_CURVE',
       'His symbiote tentacles, as his frame has it: a clay cube hanging in the air, glossy black goo pouring from '
       'its underside down onto a clay Suzanne below and spreading over her head - every arm held fast at both ends, '
       'a swelling pumping down each one on the beat, bigger with the kick, the arms swinging to a new place on each '
       'beat and writhing harder on the bass - on his blue-grey studio under three soft lights (any two objects of '
       'yours: From and To)',
       look='SYMBIOTE', env='VOID', palette='STEEL',
       layers={'Layout': 1, 'To Size': 0.9, 'Tentacles': 30, 'Thickness': 0.065, 'Reach': 1.0, 'Kick Reach': 0.0,
               'Writhe': 0.22, 'Sag': 0.3, 'Bass Writhe': 0.6, 'Beat Pulse': 1.3, 'Pulse Width': 0.1,
               'Beat Swing': 0.22},
       cam={'radius': 10.5, 'height': 2.0, 'target_z': 1.45, 'lens': 50.0, 'orbit_range': 40.0},
       rig=('BN_STUDIO', {'world': '#35373c', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': -1.0,
                          'areas': ({'name': 'Key', 'color': '#fffaf3', 'W': 450.0, 'az': -35.0, 'el': 40.0,
                                     'dist': 6.0, 'size': 6.0, 'ch': 'kick', 'rest': 0.85, 'react': 0.3},
                                    {'name': 'Rim', 'color': '#e1edff', 'W': 1200.0, 'az': 160.0, 'el': 35.0,
                                     'dist': 5.0, 'size': 3.0},
                                    {'name': 'Fill', 'color': '#ffffff', 'W': 120.0, 'az': 75.0, 'el': 15.0,
                                     'dist': 6.0, 'size': 4.0}),
                          'ground': True, 'ground_color': '#818181', 'ground_rough': 0.6, 'floor': 0.0,
                          'bloom': 0.15, 'vignette': 0.3, 'grain': 0.05}))
preset('BN_PARTICLEORB', 'Particle Orb', 'Bad Normals', 'FORCE_TURBULENCE',
       'His particle orb: a ball of fine glowing wisps, yellow at its core to lime at its edge on black, threads '
       'growing out along the flow, the kick throwing it out and lighting it up, the bass swelling and warping it',
       look='STORM_ORB', env='VOID', palette='TOXIC',
       layers={'Filaments': 3200, 'Thickness': 0.0035, 'Strength': 2.8, 'Noise Scale': 3.4, 'Steps': 12,
               'Permeability': 0.12},
       mat={'*': {'MX Accent': '#a0f962', 'MX Hot': '#fefd79'}},
       rig=('BN_VFX', {'key_W': 600.0}))
preset('BN_FRACTALBALL', 'Fractal Ball', 'Bad Normals', 'MESH_ICOSPHERE',
       'His fractal ball from straight above: one square face extruded and its top shrunk six times over (offset 0.87, '
       'scale 0.57, both halved each time), slate in the crevices and lilac at the tips - each face grown by its band '
       'round the middle, the kick pushing the growth out, the bass swelling the tops, turned inside out on the drop',
       look='FRACTAL_BLOOM', env='VOID', palette='TOXIC',
       layers={'Base': 1, 'Iterations': 6, 'Offset': 0.87, 'Scale': 0.57, 'Offset Falloff': 0.5, 'Scale Falloff': 0.5,
               'Rest': 1.0, 'Spectrum': 0.35, 'Kick Push': 0.25, 'Bass Swell': 0.15, 'Spin (turns per bar)': 0.02,
               'Drop Falloff': 0.5},
       mat={'*': {'MX Accent': '#eac6fa', 'MX Hot': '#ffffff'}},
       cam=dict(TOP_DOWN, height=12.0, lens=50.0), rig=BN_GREY)
preset('BN_ONIONDOME', 'Onion Dome', 'Bad Normals', 'MESH_ICOSPHERE',
       'His onion dome: the same six extrusions with the tops shrunk harder (scale 0.35), a crystal cushion of '
       'stepped lilac spires seen from high to one side on black, each face grown by its band, pushed out on the '
       'kick, the camera swinging slowly round it',
       look='FRACTAL_BLOOM', env='VOID', palette='TOXIC',
       layers={'Base': 1, 'Iterations': 6, 'Offset': 0.87, 'Scale': 0.35, 'Offset Falloff': 0.5, 'Scale Falloff': 0.5,
               'Rest': 1.0, 'Spectrum': 0.35, 'Kick Push': 0.25, 'Bass Swell': 0.15, 'Spin (turns per bar)': -0.02},
       mat={'*': {'MX Accent': '#eac6fa', 'MX Hot': '#ffffff'}},
       cam={'mode': 0, 'radius': 13.0, 'height': 9.5, 'target_z': 0.0, 'lens': 50.0, 'orbit_range': 50.0,
            'bars_per_orbit': 16.0, 'drift': 0.0},
       rig=('BN_VFX', {'key_W': 1600.0}))
preset('BN_PIXELHAND', 'Pixel Sort Hand', 'Bad Normals', 'VIEW_PAN',
       'His 3D pixel sorting, as the kit\'s thumbnail has it: the white stone arm and hand of The Creation of Adam '
       'reaching across the frame, dense 4 mm streaks of the stone\'s own colour hanging straight down off every top '
       'ridge as if its pixels were sorted - short fringes on the fingers, curtains under the back of the hand, a '
       'few pulled long, the tips a touch brighter - each longer as its band is loud, every kick a melt down them '
       'all, on his dark backdrop lifting to blue-grey (any mesh of yours: Your Object, or drop a 3D file)',
       look='PIXEL_HAND', env='VOID', palette='STEEL',
       mat={'*': {'MX Stone': '#f0eeeb', 'MX Stone Dark': '#8e8983', 'MX Lit Streaks': 1.0, 'MX Roughness': 1.0}},
       rig=('BN_STUDIO', {'world': '#121417', 'radial': ((0.171, 0.188, 0.212), 0.98, (0.72, -0.12)),
                          'ambient': ('#7d838c', 1.0), 'view': 'AgX', 'look': 'None', 'exposure': 0.0,
                          'areas': ({'name': 'Key', 'color': '#fff8ee', 'W': 520.0, 'az': 140.0, 'el': 55.0,
                                     'dist': 5.0, 'size': 5.0, 'ch': 'kick', 'rest': 0.92, 'react': 0.15},
                                    {'name': 'Fill', 'color': '#dfe6ff', 'W': 60.0, 'az': -25.0, 'el': 12.0,
                                     'dist': 5.0, 'size': 4.0, 'shadow': False}),
                          'bloom': 0.08, 'vignette': 0.08, 'grain': 0.03}))
preset('BN_MIRROR', 'Mirror Dimension', 'Bad Normals', 'MOD_MIRROR',
       'His extrude fractal folded through his 3D kaleidoscope: a crystal ball of shrinking spikes, a band a face, '
       'pushed out on the kick and turned inside-out on the drop, mirrored into a mandala under one soft spot, '
       'painted in brush strokes',
       look='FRACTAL_BLOOM', env='VOID', palette='TOXIC', rig='BN_PAINT', vfx='PAINT',
       fx=[('*', 'KALEIDO', {})],
       cam={'lens': 50.0})
preset('BN_STORM', 'Leaky Storm', 'Bad Normals', 'FORCE_TURBULENCE',
       'His particle orb: a ball of turbulent filaments with a sticky skin that draws the spectrum, bursting '
       'blood-red leaks on the drops and melting into pixel-sort streaks on the wobble, under one point light',
       look='STORM_ORB', env='VOID', palette='BLOOD', rig='BN_VFX', layers={'Filaments': 1500},
       fx=[('*', 'DRIP', {'Streaks': 500})])
# (v33: more of his tutorials - his shockwave domes in his hologram skin, the music in their delay line)
preset('BN_SHOCKDOMES', 'Shock Domes', 'Bad Normals', 'MESH_UVSPHERE',
       'His shockwaves as domes on a dark floor: nested see-through shells round a bright core drawn in hologram lines - '
       'every kick born at the core as a bright dome swelling out through the others and fading, each shell rippled '
       'by the spectrum round it, under his one point light',
       look='SHOCK_DOMES', env='VOID', palette='STEEL', rig=('BN_VFX', {'key_W': 600.0, 'ground': True,
                                                                         'floor': -1.0}))
preset('BN_SHOCKSPHERE', 'Shock Sphere', 'Bad Normals', 'SHADING_WIRE',
       'His shockwaves as whole spheres floating in the dark: magenta shells swelling out of a white-hot core on '
       'every kick and snare, faster and further, rippling with the spectrum, the nest turning',
       look='SHOCK_DOMES', env='VOID', palette='STEEL',
       layers={'Dome': 0.0, 'Speed': 7.0, 'Shells': 14, 'Spacing': 0.3, 'Ripple': 0.3, 'Snare Hits': 0.9,
               'Spin (turns per bar)': 0.05},
       mat={'*': {'MX Accent': '#ff3ad8', 'MX Cool': '#7a5cff', 'MX Hot': '#fff0fb', 'MX Fire': '#2fd8ff',
                  'MX Lines': 5.0, 'MX Line': 0.016, 'MX Outline': 1.3, 'MX Glow': 2.4}},
       place={'Shock Domes': {'loc': (0.0, 0.0, 0.6)}}, cam={'target_z': 0.6, 'height': 1.8, 'radius': 16.0},
       rig=('BN_VFX', {'key_W': 400.0}))
# (v33 wave 2: his pixel sort (Feb 2026) three ways, the streaks as long as their bands are loud)
preset('BN_MELTDOWN', 'Melt Down', 'Bad Normals', 'SORTALPHA',
       'His pixel sort: streaks of colour melting down off a dark turning stone as if its pixels were sorted, each '
       'the colour of the height it hangs from, as long as its band is loud (lows on the left) - every kick a melt '
       'down all of them, the hits dripping down the streaks - under his one point light',
       look='PIXEL_SORT', env='VOID', palette='STEEL', rig=('BN_VFX', {'key_W': 1100.0, 'ground': False}))
# (v34, round 7 on Melt Down, Shock Domes and Shock Sphere: "variations of this one in a green crt look as if its an
# old HUD display or something ... maybe some multiple variations"; on Steel Kaleido: "Kaleido effects with other
# artists presets")
preset('BN_MELTHUD', 'Melt Down HUD', 'Bad Normals', 'SORTALPHA',
       'His pixel sort on an old green HUD display: the streaks melting off the turning stone, each as long as its '
       'band is loud, in a few levels of green phosphor on a curved tube - their outlines glowing on the kick, every '
       'line showing, the picture pumping with the bass and splitting on the snare',
       look='PIXEL_SORT', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#b8ffc6', 'MX Hot': '#ffffff', 'MX Cool': '#3c8a50'}},
       rig=('BN_VFX', {'key_W': 1100.0, 'ground': False}), vfx='HUD_GREEN')
preset('BN_MELTSCOPE', 'Melt Down Scope', 'Bad Normals', 'SORTALPHA',
       'His pixel sort on a dead green terminal, close in: the stone filling the screen, the streaks pouring off it '
       'longer and denser, every kick a melt down all of them - mono green phosphor on a curved tube with no mask, '
       'every line showing, glowing with the bass',
       look='PIXEL_SORT', env='VOID', palette='STEEL',
       layers={'Length': 0.22, 'Kick Melt': 0.7, 'Density': 30},
       mat={'*': {'MX Accent': '#b8ffc6', 'MX Hot': '#ffffff', 'MX Cool': '#3c8a50'}},
       cam={'radius': 7.0, 'lens': 40.0}, rig=('BN_VFX', {'key_W': 850.0, 'ground': False}), vfx='WOLFS_TERMINAL')
preset('BN_DOMESRADAR', 'Domes Radar', 'Bad Normals', 'MESH_UVSPHERE',
       'His shockwave domes seen from straight above on an old green radar: the shells as rings of phosphor swelling '
       'out of the bright core on every kick and fading, each rippled by the spectrum round it, the nest turning - '
       'a few levels of green on a curved tube, every line showing',
       look='SHOCK_DOMES', env='VOID', palette='STEEL',
       layers={'Speed': 5.5, 'Spin (turns per bar)': 0.05},
       mat={'*': {'MX Accent': '#b8ffc6', 'MX Cool': '#3c8a50', 'MX Hot': '#ffffff', 'MX Fire': '#e8ffe8',
                  'MX Glow': 1.5}},
       cam={'mode': 0, 'radius': 1.2, 'height': 15.0, 'target_z': -1.0, 'lens': 35.0, 'orbit_range': 0.0,
            'drift': 0.0},
       rig=('BN_VFX', {'key_W': 600.0, 'ground': True, 'floor': -1.0}), vfx='HUD_GREEN')
preset('BN_SPHEREHUD', 'Sphere HUD', 'Bad Normals', 'SHADING_WIRE',
       'His shockwaves as whole spheres on an old green HUD: shells swelling out of a white-hot core on every kick and '
       'snare, rippling with the spectrum, the nest turning - in a few levels of green phosphor on a curved tube, '
       'their outlines glowing on the kick',
       look='SHOCK_DOMES', env='VOID', palette='STEEL',
       layers={'Dome': 0.0, 'Speed': 7.0, 'Shells': 14, 'Spacing': 0.3, 'Ripple': 0.3, 'Snare Hits': 0.9,
               'Spin (turns per bar)': 0.05, 'Core': 0.2},
       mat={'*': {'MX Accent': '#b8ffc6', 'MX Cool': '#3c8a50', 'MX Hot': '#ffffff', 'MX Fire': '#e8ffe8',
                  'MX Lines': 5.0, 'MX Line': 0.012, 'MX Outline': 0.8, 'MX Glow': 0.7}},
       place={'Shock Domes': {'loc': (0.0, 0.0, 0.6)}}, cam={'target_z': 0.6, 'height': 1.8, 'radius': 22.0},
       rig=('BN_VFX', {'key_W': 400.0}), vfx='HUD_GREEN')
# ------------------------------------------------------------------------------------ CGMatter
preset('CGM_ASCII', 'ASCII Tunnel', 'CGMatter', 'FONT_DATA',
       'His demoscene polar tunnel in ASCII on a CRT: rings rushing out of the throat on every beat, a wedge per '
       'band, the drop filling it with #%@, a cool screen glow',
       look='ASCII_TUNNEL', env='VOID', palette='SICK', rig='CGM_CRT',
       layers={'*': {'Contrast': 0.75, 'Drop Contrast': 0.5}}, mat={'*': {'MX Glow': 12.0}})
# v29: CGMatter's Lantern Light inside a closed piece (the sponge, the gyroid) - a near-point light blazing on the kick,
# the haze hanging round it, no floor: as Ducky 3D's Core Light lights his blooms
INSIDE = {'radius': 0.04, 'lantern_react': 1.5, 'radial': True, 'haze': 0.1, 'ground': False,
          'look': 'AgX - High Contrast', 'vignette': 0.35}
preset('CGM_LANTERN', 'Shell Lantern', 'CGMatter', 'LIGHT_POINT',
       'His nested shells round one small light: seven slotted bowls turning out of phase, a band each, the light '
       'inside swelling on the kick and throwing beams out through the slots into the fog',
       look='LANTERN', env='VOID', palette='BLOOD', rig='CGM_LANTERN', cam={'drop_zoom': 0.0})
preset('CGM_MENGER', 'Menger Lantern', 'CGMatter', 'MOD_REMESH',
       'A Menger sponge of dark stone round a light that throws beams out through its tunnels: a quarter turn every '
       'bar sweeps them through the haze, the bass breathes its blocks apart, the light blazes on the kick',
       look='MENGER_LANTERN', env='VOID', palette='EMBER', rig=('CGM_LANTERN', dict(INSIDE, color='#ffd7a6',
                                                                                 lantern_W=3500.0)))
preset('CGM_MENGERDRIFT', 'Menger Drift', 'CGMatter', 'ORIENTATION_GIMBAL',
       'The Menger Lantern always moving: the sponge turning and tumbling slowly on its own, its beams sweeping the '
       'haze all the time, an eighth of a turn on each bar and a lurch on every beat on top, the bass breathing its '
       'blocks apart, the light blazing on the kick',
       look='MENGER_LANTERN', env='VOID', palette='EMBER',
       rig=('CGM_LANTERN', dict(INSIDE, color='#ffd7a6', lantern_W=3500.0)),
       layers={'*': {'Drift (turns a minute)': 1.2, 'Tumble': 9.0, 'Quarter Turns (per bar)': 0.5, 'Snap': 2.0,
                     'Beat Lurch': 0.01}})
preset('CGM_GYROID', 'Gyroid Core', 'CGMatter', 'MESH_UVSPHERE',
       'A dark ceramic gyroid lattice round a hot core, its tunnels pouring the light out in rays: a wave of heat on '
       'every hit, the walls swelling with the bass and opening in the drop',
       look='GYROID_CORE', env='VOID', palette='EMBER', rig=('CGM_LANTERN', dict(INSIDE, color='#ffc489',
                                                                              lantern_W=1200.0)))
preset('CGM_GYROIDDRIFT', 'Gyroid Drift', 'CGMatter', 'ORIENTATION_GIMBAL',
       'The Gyroid Core always moving: the lattice turning and tumbling slowly on its own, its rays sweeping round, '
       'a lurch on every beat on top, a wave of heat out through the walls on every hit, the walls swelling with '
       'the bass',
       look='GYROID_CORE', env='VOID', palette='EMBER',
       rig=('CGM_LANTERN', dict(INSIDE, color='#ffc489', lantern_W=1200.0)),
       layers={'*': {'Drift (turns a minute)': 1.5, 'Tumble': 12.0, 'Turn (turns per bar)': 0.0, 'Beat Lurch': 0.012}})
preset('CGM_MANDALA', 'Spiral Mandala', 'CGMatter', 'FORCE_VORTEX',
       'Rings of neon spirals drawn out by their bands, turning against each other over a dark floor that mirrors '
       'them: highs round the outside, the sub in the middle',
       look='MANDALA', env='VOID', palette='TOXIC', rig='CGM_STUDIO',
       place={'*': {'loc': (0.0, 0.3, 1.6)}},
       cam={'mode': 1, 'radius': 11.5, 'height': 2.6, 'target_z': 1.5, 'lens': 32.0})

# ------------------------------------------------------------------------------------ Ducky 3D
# v28: one technique each, alone in his light (no set, no effects, no Visual FX), the music in the technique itself
preset('DK_SPIKY', 'Spiky Ball', 'Ducky 3D', 'PARTICLES',
       'His own song-driven urchin: hair-thin glowing spikes from one centre, a new random few shot out on every kick '
       'and falling back with their tips flaring, a smaller few on the snare, the rest rippling with their bands over '
       'a slow spin',
       look='SPIKY_BALL', env='VOID', palette='STEEL', rig='DK_VOID')
preset('DK_CIRCUIT', 'Circuit Board', 'Ducky 3D', 'NODE_COMPOSITING',
       'His CPU board: a bevelled chip on a dark board and glass data wires stepping out from it like circuit '
       'traces; the song is the data - every hit bursting out of the chip and racing to the board\'s edge, each wire '
       'carrying its band, the snare and hats as faster traffic',
       look='CIRCUIT_BOARD', env='VOID', palette='STEEL', rig='DK_POOLS')
preset('DK_CORERING', 'Core Ring', 'Ducky 3D', 'MESH_CIRCLE',
       'His CPU board as a mandala alone on black, the camera orbiting it from above, a turn every 8 bars and every '
       'kick pushing it on round: a round chip with a glowing core ring in three rings of stepped traces; every kick '
       'sends a ring of light rippling out through all of them, the core flashing as it leaves',
       look='CORE_RING', env='VOID', palette='STEEL', rig=('DK_POOLS', {'layout': 'ring'}))
GLITCH_RIG = ('DK_VOID', {'haze': 0.03, 'haze_center': (0.0, 30.0, 0.0), 'distortion': 0.03, 'dispersion': 0.03})
# v30: his lens on the Glitch Grid - a full-frame fisheye, one with the lens's hard black edge (v31: the hard warp
# dropped in round 4)
GLITCH_FISH = ('DK_VOID', dict(GLITCH_RIG[1], distortion=0.45, dispersion=0.04, fit=True))
GLITCH_LENS = ('DK_VOID', dict(GLITCH_RIG[1], distortion=0.6, dispersion=0.06, fit=False))
preset('DK_GLITCH', 'Glitch Panels', 'Ducky 3D', 'MOD_LATTICE',
       'His hologram glitch grids flown through at a steady speed from the tempo: wire panels dressed like a HUD - '
       'frames, corner brackets, a turning dial, a read-out of the spectrum - whose dots and squares pop in glitchy '
       'patches, reshuffled on every beat: dots on the hats, squares on the snare, the wires flashing on the kick',
       look='GLITCH_PANELS', env='VOID', palette='STEEL', rig=GLITCH_RIG)
preset('DK_GLITCHGRID', 'Glitch Grid', 'Ducky 3D', 'MESH_GRID',
       'Small hologram panels three by three round an open middle you fly through at a steady speed from the tempo, '
       'each with its own frames, dial and read-out: dots popping on the hats, squares on the snare, the wires '
       'flashing on the kick, a new pattern on every beat',
       look='GLITCH_GRID', env='VOID', palette='STEEL', rig=GLITCH_RIG)
preset('DK_GLITCHFISH', 'Glitch Fisheye', 'Ducky 3D', 'MESH_UVSPHERE',
       'The Glitch Grid through a fisheye: a 16 mm lens and his lens distortion bending the small hologram panels '
       'round the open middle as you fly through it at a steady speed from the tempo - dots on the hats, squares on '
       'the snare, the wires flashing on the kick',
       look='GLITCH_GRID', env='VOID', palette='STEEL', rig=GLITCH_FISH, cam={'lens': 16.0})
preset('DK_GLITCHLENS', 'Glitch Lens', 'Ducky 3D', 'SHADING_SOLID',
       'The Glitch Grid seen through a hard-edged fisheye lens: the panels bulging round the open middle inside a '
       'black lens edge with a coloured fringe, flown through at a steady speed from the tempo, popping with the '
       'hats and the snare',
       look='GLITCH_GRID', env='VOID', palette='STEEL', rig=GLITCH_LENS, cam={'lens': 16.0})
preset('DK_GLITCHWALL', 'Glitch Wall', 'Ducky 3D', 'IMAGE_PLANE',
       'Hologram walls bigger than the frame flown through one after another at a steady speed from the tempo, a '
       'turning reticle lining up into rings ahead: dots popping on the hats, squares on the snare, the wires '
       'flashing on the kick, a new pattern on every beat',
       look='GLITCH_WALL', env='VOID', palette='STEEL', rig=GLITCH_RIG)
preset('DK_GLITCHTUNNEL', 'Glitch Tunnel', 'Ducky 3D', 'VIEW_PERSPECTIVE',
       'A square tunnel lined with hologram panels flown down at a steady speed from the tempo: every kick a ring of '
       'light born at the front that races away down the walls, the dots popping on the hats and the squares on the '
       'snare in its wake, the far end fading to black',
       look='GLITCH_TUNNEL', env='VOID', palette='STEEL', rig=GLITCH_RIG)
preset('DK_GLITCHCYL', 'Glitch Cylinder', 'Ducky 3D', 'MESH_CYLINDER',
       'A round tunnel of hologram panels - fourteen walls bent onto a cylinder - flown down at a steady speed from '
       'the tempo: every kick a ring of light born at the front racing away down it, the dots and squares popping in '
       'its wake, the far end fading to black',
       look='GLITCH_TUNNEL', env='VOID', palette='STEEL', rig=GLITCH_RIG,
       layers={'Walls': 14, 'Round': 1.0, 'Width': 5.0, 'Spacing': 2.8, 'Panels': 12, 'Columns': 10, 'Rows': 18,
               'Square Columns': 5, 'Square Rows': 9})
preset('DK_GLITCHPULSE', 'Glitch Pulse', 'Ducky 3D', 'SEQUENCE',
       'The Glitch Tunnel driven harder by the beat: every beat a flash of the panels racing down the walls and a '
       'burst of dots and squares, the pattern reshuffled every half beat, the kick\'s ring of light twice as '
       'bright, more popping on the hats and the snare',
       look='GLITCH_TUNNEL', env='VOID', palette='STEEL', rig=GLITCH_RIG,
       layers={'Beat Pulse': 1.6, 'Beat Pops': 0.14, 'Kick Flash': 4.0, 'Hats Pops': 0.1, 'Snare Pops': 0.18,
               'Drop Pops': 0.06, 'Every': 'Half Beat'})
preset('DK_STRANDS', 'Vortex Strands', 'Ducky 3D', 'FORCE_VORTEX',
       'His frozen particle paths: a flat galaxy of hair-thin glowing strands thrown out through a vortex, each '
       'carrying the band and the hit of the moment it left - every kick a bright wave of long strands',
       look='VORTEX_STRANDS', env='VOID', palette='STEEL', rig='DK_VOID')
preset('DK_PLASMA', 'Plasma Orb', 'Ducky 3D', 'SHADING_RENDERED',
       'His glass orb full of plasma: crisp tendrils from a white-hot core to the glass, struck anew on every kick, '
       'a band a tendril, drifting along the glass between hits like a plasma ball under a fingertip',
       look='PLASMA_ORB', env='VOID', palette='TOXIC', rig='DK_ORB')
preset('DK_NETWORK', 'Network Sphere', 'Ducky 3D', 'MESH_ICOSPHERE',
       'His concert hero: a web of thin wires and nodes round a big core whose rim is a ring of light flaring on '
       'the kick; the nodes light on the hats, a band each, the web breathing with the bass',
       look='NETWORK_SPHERE', env='VOID', palette='SICK', rig='DK_CONCERT')
preset('DK_CASCADE', 'Ring Cascade', 'Ducky 3D', 'MESH_TORUS',
       'His nested gold rings, ring n turning n times as far: they swing round a step on every beat, the outer ones '
       'furthest, each ring lighting with its band under one wide sun',
       look='RING_CASCADE', env='VOID', palette='GOLD', rig='DK_SUN')
preset('DK_BLOOM', 'Core Bloom', 'Ducky 3D', 'LIGHT_POINT',
       'Tubes blooming out of a plasma core: a dark tangle wound round a glowing core whose light blazes on the kick '
       'and cuts god rays through the haze between the tubes, their roots glowing with their bands',
       look='CORE_BLOOM', env='VOID', palette='TOXIC', rig='DK_CORE')
preset('DK_DATABLOOM', 'Data Bloom', 'Ducky 3D', 'OUTLINER_DATA_CURVES',
       'His fibre-optic data tangle opening toward you out of a core of light: every hit a pulse born at the core '
       'racing out along every glass fibre, each fibre its band, the beat\'s packets of data between, the core '
       'blazing on the kick and cutting rays through the haze',
       look='DATA_BLOOM', env='VOID', palette='STEEL', rig=('DK_CORE', {'color': '#9fd0ff', 'core_W': 1500.0,
                                                                         'haze': 0.07}))
preset('DK_DATADRIFT', 'Data Drift', 'Ducky 3D', 'FORCE_TURBULENCE',
       'The Data Bloom always moving: thinner glowing fibres drifting on their own like weed in a slow current, the '
       'bloom turning steadily, every hit a pulse racing out along the fibres and a push that rises into the kick '
       'and settles, the core blazing on the kick',
       look='DATA_BLOOM', env='VOID', palette='STEEL', rig=('DK_CORE', {'color': '#9fd0ff', 'core_W': 1500.0,
                                                                         'haze': 0.07}),
       layers={'*': {'Fibre Width': 0.45, 'Sway': 0.14, 'Sway Speed': 0.3, 'Smooth Push': 1.0, 'Kick Push': 0.08,
                     'Beat Lurch': 0.0, 'Turn (turns per bar)': 0.0, 'Drift (turns a minute)': 0.8, 'Tumble': 6.0}})
# (v31, round 4: "instead of the texture moving/glowing can we have the literal mesh move and the texture be more
# static?": the light stays where it is, flashing in place on the hit; the hits' push runs out along the strands)
preset('DK_DATAWISP', 'Data Wisp', 'Ducky 3D', 'STROKE',
       'The Data Bloom as wisps that move with the music: hair-thin fibres whose light stays still - fixed dashes, '
       'each fibre lit by its band and flashing in place on the hit - while every hit sends a wave out along the '
       'strands that throws them outward and sideways, the bloom drifting slowly in its current',
       look='DATA_BLOOM', env='VOID', palette='STEEL', rig=('DK_CORE', {'color': '#9fd0ff', 'core_W': 1500.0,
                                                                         'haze': 0.07}),
       layers={'*': {'Fibre Width': 0.3, 'Sway': 0.16, 'Sway Speed': 0.18, 'Smooth Push': 1.0, 'Kick Push': 0.16,
                     'Push Travel': 1.0, 'Wave Speed': 4.0, 'Hit Whip': 0.14, 'Light Motion': 0.0, 'Dashes': 5.0,
                     'Beat Lurch': 0.0, 'Turn (turns per bar)': 0.0, 'Drift (turns a minute)': 0.5, 'Tumble': 10.0,
                     'Traffic': 0.8, 'Pulse Glow': 3.0}})
# (v32, round 5 on Data Wisp: "amazing work. can u do some other variations like this one": its mesh moving and its
# light standing still, in ember, in violet with more dashes, and in a cloud lit by the core)
WISP = {'Fibre Width': 0.3, 'Sway': 0.16, 'Sway Speed': 0.18, 'Smooth Push': 1.0, 'Kick Push': 0.16,
        'Push Travel': 1.0, 'Wave Speed': 4.0, 'Hit Whip': 0.14, 'Light Motion': 0.0, 'Dashes': 5.0, 'Beat Lurch': 0.0,
        'Turn (turns per bar)': 0.0, 'Drift (turns a minute)': 0.5, 'Tumble': 10.0, 'Traffic': 0.8, 'Pulse Glow': 3.0}
# (v33, round 6: Wisp Ember dropped)
preset('DK_WISPVIOLET', 'Violet Wisp', 'Ducky 3D', 'STROKE',
       'Data Wisp in violet: more, shorter dashes standing still along hair-thin fibres in violet and pink, the whip '
       'of every hit throwing them wider round a pale core',
       look='DATA_BLOOM', env='VOID', palette='STEEL',
       rig=('DK_CORE', {'color': '#d6a8ff', 'core_W': 1500.0, 'haze': 0.07, 'haze_color': '#efe0ff'}),
       layers={'*': dict(WISP, **{'Dashes': 8.0, 'Traffic': 1.0, 'Hit Whip': 0.2, 'Kick Push': 0.2})},
       mat={'*': {'MX Accent': '#a64dff', 'MX Hot': '#ffe6ff'}})
preset('DK_WISPCLOUD', 'Wisp Cloud', 'Ducky 3D', 'STROKE',
       'Data Wisp inside a cloud: the fibres whipping out of a bank of mist lit blue from the core, their fixed dashes '
       'glinting through it, the cloud glowing brighter on every kick',
       look='DATA_BLOOM', env='VOID', palette='STEEL',
       rig=('DK_CORE', {'color': '#9fd0ff', 'core_W': 1600.0, 'haze': 0.09, 'haze_size': (14.0, 14.0, 10.0),
                        'radial': False, 'clouds': 0.85, 'cloud_scale': 0.35, 'cloud_cover': 0.55, 'cloud_glow': 0.05,
                        'cloud_color': '#3f6fd0'}),
       layers={'*': WISP})
preset('DK_CRACKLE', 'Crackle Ring', 'Ducky 3D', 'FORCE_CHARGE',
       'His crackling energy ring alone: strands braided round a white-hot core line, arcs leaping off it, a sector '
       'a band, a new crackle every beat; the build charges it and the drop discharges it',
       look='CRACKLE_RING', env='VOID', palette='STEEL', rig='DK_VOID', cam={'radius': 10.0})
preset('DK_OPART', 'Op-Art Ring', 'Ducky 3D', 'MOD_SCREW',
       'His op-art ring alone: slabs round a ring, each turned a whole multiple further than the last, a moire of '
       'glowing edges over black that re-patterns on the drop, each slab growing with its band',
       look='OPART', env='VOID', palette='MOON', rig='DK_VOID')
preset('DK_RIPPLE', 'Ripple Cells', 'Ducky 3D', 'MESH_GRID',
       'His VJ grid of cells: lit like an LED meter, dropping ripples on every beat, a few lit cells at a time, '
       'over a black glossy floor lit only by soft lights out of the shot',
       look='RIPPLES', env='VOID', palette='SICK', rig='DK_STUDIO', mat={'*': {'MX Glow': 6.0, 'MX Base Glow': 0.6}})
preset('DK_THROAT', 'Cable Throat', 'Ducky 3D', 'FORCE_VORTEX',
       'A throat of swirling cables spiralling into a red-hot vanishing point and nothing else: the glowing ones '
       'carry the waveform as light, every hit a jolt racing down them into the depth, the deep light beating with '
       'the kick',
       look=None, env='THROAT', palette='BLOOD', rig=('DK_TUNNEL', {'gamma': 0.9}))
# v29: more tunnels where the music drives the light down the tunnel, like the Cable Throat (the user's "great work")
preset('DK_LATTICE', 'Lattice Tunnel', 'Ducky 3D', 'MOD_WIREFRAME',
       'Inside his organic lattice tunnel: dark bony webs round a super-thin orange wire grid; every kick is a jolt '
       'of the waveform\'s peak born at the front and racing along the wire into the depth, more of the web '
       'carrying it in the drop, the bass swelling the webs',
       look='LATTICE_TUNNEL', env='VOID', palette='EMBER',
       rig=('DK_TUNNEL', {'lens_color': '#4f7dff', 'lens_W': 1500.0, 'ahead_W': 0.0, 'far_color': '#3d6dff',
                          'far_W': 3000.0, 'far_at': 40.0, 'haze': 0.004, 'haze_color': '#5d86ff',
                          'haze_center': (0.0, 50.0, 0.4), 'haze_size': (16.0, 120.0, 16.0),
                          'look': 'AgX - Very High Contrast'}))
preset('DK_LATTICEICE', 'Lattice Ice', 'Ducky 3D', 'FREEZE',
       'The Lattice Tunnel without its red lines: the wire grid dark until a jolt runs through it, then white-hot to '
       'ice blue - every kick a jolt of the waveform\'s peak born at the front and racing into the depth through the '
       'dark bony webs in his cold blue light',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL', layers={'Rest Glow': 0.0},
       mat={'*': {'MX Accent': '#2f6bff', 'MX Hot': '#e2eeff'}},
       rig=('DK_TUNNEL', {'lens_color': '#4f7dff', 'lens_W': 1500.0, 'ahead_W': 0.0, 'far_color': '#3d6dff',
                          'far_W': 3000.0, 'far_at': 40.0, 'haze': 0.004, 'haze_color': '#5d86ff',
                          'haze_center': (0.0, 50.0, 0.4), 'haze_size': (16.0, 120.0, 16.0),
                          'look': 'AgX - Very High Contrast'}))
# (v31, round 4 on Lattice Ice: "a variant that has all the mesh twist with the beat as well and has some
# fog/atmospheric look to it")
preset('DK_LATTICETWIST', 'Lattice Twist', 'Ducky 3D', 'MOD_SCREW',
       'Lattice Ice wrung by the beat in a cold fog: the whole tunnel of bony webs and ice-blue wire twisting round '
       'you one way on a beat and back on the next, every kick wringing it further, banks of pale mist drifting '
       'through it - every kick a jolt racing into the depth',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL',
       layers={'Rest Glow': 0.03, 'Beat Twist': 9.0, 'Kick Twist': 5.0, 'Twist Ease': 3.0},
       mat={'*': {'MX Accent': '#2f6bff', 'MX Hot': '#e2eeff'}},
       rig=('DK_TUNNEL', {'lens_color': '#4f7dff', 'lens_W': 1500.0, 'ahead_W': 0.0, 'far_color': '#3d6dff',
                          'far_W': 3000.0, 'far_at': 40.0, 'haze': 0.03, 'haze_color': '#b9cbff',
                          'haze_center': (0.0, 40.0, 0.4), 'haze_size': (20.0, 90.0, 20.0), 'clouds': 0.7,
                          'cloud_scale': 0.09, 'cloud_cover': 0.45, 'cloud_glow': 0.04, 'cloud_color': '#4f72ff',
                          'cloud_flow': 4.0, 'look': 'AgX - Very High Contrast', 'bloom': 0.45, 'threshold': 0.8}))
# (v32, round 5 on Lattice Twist: "BRO AMAZING. can u do some more variations with this organic twisted mesh ...
# maybe intertwine this with the crt terrain?")
LATTICE_FOG = {'lens_color': '#4f7dff', 'lens_W': 1500.0, 'ahead_W': 0.0, 'far_color': '#3d6dff', 'far_W': 3000.0,
               'far_at': 40.0, 'haze': 0.03, 'haze_color': '#b9cbff', 'haze_center': (0.0, 40.0, 0.4),
               'haze_size': (20.0, 90.0, 20.0), 'clouds': 0.7, 'cloud_scale': 0.09, 'cloud_cover': 0.45,
               'cloud_glow': 0.04, 'cloud_color': '#4f72ff', 'cloud_flow': 4.0, 'look': 'AgX - Very High Contrast',
               'bloom': 0.45, 'threshold': 0.8}
preset('DK_LATTICECOIL', 'Lattice Coil', 'Ducky 3D', 'MOD_SCREW',
       'Lattice Twist wound tighter: the bony webs and the violet wire coiling round you twice as hard on every beat '
       'and back on the next, the kick wringing them further, the tunnel gliding on faster through violet mist',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL',
       layers={'Rest Glow': 0.04, 'Beat Twist': 18.0, 'Kick Twist': 8.0, 'Twist Ease': 4.0,
               'Speed (tiles per beat)': 0.125},
       mat={'*': {'MX Accent': '#8a4dff', 'MX Hot': '#f0e2ff'}},
       rig=('DK_TUNNEL', dict(LATTICE_FOG, lens_color='#9a6dff', far_color='#7a4dff', haze_color='#d6c8ff',
                              cloud_color='#6a4fff')))
preset('DK_LATTICEEMBER', 'Lattice Ember', 'Ducky 3D', 'MOD_SCREW',
       'Lattice Twist in fire, kept dark: the black webs wringing round you on the beat, their wire glowing orange to '
       'white-hot, the jolts of the kick racing into patches of red smoke with black between them',
       look='LATTICE_TUNNEL', env='VOID', palette='EMBER',
       layers={'Rest Glow': 0.03, 'Beat Twist': 9.0, 'Kick Twist': 5.0, 'Twist Ease': 3.0},
       mat={'*': {'MX Accent': '#ff4a12', 'MX Hot': '#ffe2c4', 'MX Metal': '#1a1a1c'}},
       # (v33, round 6: "add more black into this one to balance it out? it seems a bit too red": the lights
       # whiter, the smoke greyer and in patches - black between them and at the edges - the webs darker)
       rig=('DK_TUNNEL', dict(LATTICE_FOG, lens_color='#ffb08a', lens_W=1500.0, far_color='#ff3a12', far_W=2400.0,
                              haze=0.024, haze_color='#b09a90', clouds=0.8, cloud_cover=0.4, cloud_glow=0.045,
                              cloud_color='#7a1c0c')))
preset('DK_LATTICEISO', 'Lattice Isolines', 'Ducky 3D', 'MOD_SCREW',
       'The lattice and the isoline land intertwined: magenta and cyan contour lines wound round you between the '
       'dark bony webs where the wire runs, the lattice wringing one way on the beat while the land twists the other, '
       'every kick a jolt racing into the depth and the land closing in',
       look='LATTICE_ISO', env='VOID', palette='STEEL',
       mat={'Isoline Land': {'MX Glow': 1.1, 'MX Hill': 0.05}},
       rig=('DK_TUNNEL', dict(LATTICE_FOG, clouds=0.0, haze=0.012, lens_W=900.0)))
# (v33, round 6 on Lattice Isolines: "can we do one that kind of looks like the inside of an organic alien body?
# maybe add clouds and fog, have it be organ colours but alien")
preset('DK_LATTICEGUT', 'Alien Body', 'Ducky 3D', 'MOD_SCREW',
       'Inside an alien body: the lattice\'s webs turned to wet pink flesh glowing from within, its wire a '
       'bile-green nerve carrying the jolts of the kick into the depth, the isoline land wound round between them as '
       'veins of rose and violet with green tips - all of it wringing on the beat through a warm red mist and drifting '
       'banks of dark crimson cloud',
       look='LATTICE_ISO', env='VOID', palette='STEEL',
       mat={'Lattice Tunnel': {'MX Metal': '#8a2a3a', 'MX Metallic': 0.0, 'MX Flesh': 0.6, 'MX Wet': 1.0,
                               'MX Roughness': 0.38, 'MX Accent': '#7dffb0', 'MX Hot': '#eafff2'},
            'Isoline Land': {'MX Accent': '#ff4f8a', 'MX Cool': '#b04dff', 'MX Hot': '#fff0f6', 'MX Fire': '#7dffb0',
                             'MX Glow': 1.0, 'MX Hill': 0.2}},
       rig=('DK_TUNNEL', dict(LATTICE_FOG, lens_color='#ffc0cc', lens_W=1400.0, far_color='#ff2a5a', far_W=2600.0,
                              haze=0.03, haze_color='#ff9ab0', clouds=0.8, cloud_cover=0.5, cloud_glow=0.05,
                              cloud_color='#7a1030', cloud_flow=3.0)))
preset('DK_STREAK', 'Streak Tunnel', 'Ducky 3D', 'MESH_CYLINDER',
       'His dark metal streak tube: every hit lays streaks at the front that rush away down the walls - white on the '
       'kick, orange on the snare, blue with the bass - the drop filling the walls, a blue disc far down flaring as '
       'the light lands',
       look='STREAK_TUNNEL', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_color': '#bcd2ff', 'lens_W': 250.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.003,
                          'haze_center': (0.0, 50.0, 0.4), 'haze_size': (10.0, 120.0, 10.0),
                          'look': 'AgX - Very High Contrast', 'bloom': 0.22, 'threshold': 1.0}))
preset('DK_HYPER', 'Hyperspace', 'Ducky 3D', 'FORCE_WIND',
       'His light-speed jump: thin blue and white streaks converging on a glow at the vanishing point, each lit by '
       'its band at the moment its depth stands for - every kick and snare a ring of light flying away down them, '
       'the drop stretching them into the jump',
       look='HYPERSPACE', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_color': '#cfe0ff', 'lens_W': 40.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.02,
                          'haze_color': '#ffffff', 'haze_center': (0.0, 60.0, 0.4), 'haze_size': (10.0, 140.0, 10.0),
                          'look': 'AgX - Medium High Contrast', 'bloom': 0.28, 'threshold': 1.0}))
# (big banks of cloud with dark gaps between them, flown through, glowing a little bluer-violet than the streaks:
# picked from six renders - the haze 70 m deep so the clouds don't pile up into one glow at the vanishing point)
HYPER_CLOUDS = {'lens_color': '#cfe0ff', 'lens_W': 40.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.06,
                'haze_color': '#c9d8ff', 'haze_center': (0.0, 35.0, 0.4), 'haze_size': (16.0, 70.0, 16.0),
                'clouds': 0.9, 'cloud_scale': 0.05, 'cloud_cover': 0.35, 'cloud_glow': 0.3, 'cloud_color': '#4a62ff',
                'cloud_flow': 12.0, 'look': 'AgX - Medium High Contrast', 'bloom': 0.55, 'threshold': 0.8}
preset('DK_HYPERCLOUD', 'Hyperspace Clouds', 'Ducky 3D', 'OUTLINER_OB_VOLUME',
       'The light-speed jump through clouds: his streaks converging on the glow at the vanishing point through banks '
       'of blue cloud flying at you, lit from within and glowing brighter on the kick, softening the streaks as they '
       'pass - every kick and snare a ring of light flying away down them',
       look='HYPERSPACE', env='VOID', palette='STEEL', rig=('DK_TUNNEL', HYPER_CLOUDS))
preset('DK_HYPERRUSH', 'Hyperspace Rush', 'Ducky 3D', 'FF',
       'Hyperspace faster: the streaks longer and flown at twice the speed, the jump stretching them further in the '
       'drop, every kick a brighter ring of light flying away down them',
       look='HYPERSPACE', env='VOID', palette='STEEL',
       layers={'Speed (tiles per beat)': 0.55, 'Stretch': 2.4, 'Length': 9.0, 'Kick Flash': 2.0, 'Drop Rush': 1.0},
       rig=('DK_TUNNEL', {'lens_color': '#cfe0ff', 'lens_W': 40.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.02,
                          'haze_color': '#ffffff', 'haze_center': (0.0, 60.0, 0.4), 'haze_size': (10.0, 140.0, 10.0),
                          'look': 'AgX - Medium High Contrast', 'bloom': 0.32, 'threshold': 1.0}))
# (v31, round 4 on Hyperspace Clouds: "one where the clouds are more dark and moody like on earth and the beams are
# sort of like lightning": dark slate storm clouds lit from inside by flashes on the kick and the snare, a share of
# the streaks jagged bolts struck anew on every kick)
# (v32, round 5: "have the clouds be more in front": the cloud box starts at the lens and is densest within 30 m)
HYPER_STORM = {'lens_color': '#cfe0ff', 'lens_W': 20.0, 'ahead_W': 0.0, 'far_W': 900.0, 'far_color': '#7f93c9',
               'far_at': 62.0, 'haze': 0.1, 'haze_color': '#7a8296', 'haze_center': (0.0, 19.0, 0.4),
               'haze_size': (18.0, 42.0, 18.0), 'clouds': 0.95, 'cloud_scale': 0.055, 'cloud_cover': 0.62,
               'cloud_glow': 0.05, 'cloud_color': '#4a5675', 'cloud_flow': 10.0,
               'bolts': (('#dfe8ff', 11000.0, (-7.0, 4.0, -28.0), 'kick'), ('#eef2ff', 9000.0, (8.0, 2.5, -40.0),
                                                                            'snare'),
                         ('#c6d4ff', 6000.0, (1.5, -3.0, -20.0), 'kick')),
               'look': 'AgX - Medium High Contrast', 'exposure': -0.2, 'bloom': 0.5, 'threshold': 0.9}
# (v33, round 6 on Storm Data and Storm Bolts: "can we crank up the clouds a lot": half as much air again, all of it
# cloud, in banks twice as big lit four times as bright, dark gaps kept between them)
STORM_CLOUDS = dict(HYPER_STORM, haze=0.16, clouds=1.0, cloud_cover=0.5, cloud_scale=0.04, cloud_glow=0.2,
                    cloud_color='#4a5675', haze_size=(22.0, 46.0, 22.0))
HYPER_STORM_LAYERS = {'Streaks': 420, 'Bolts': 0.12, 'Jag': 0.35, 'Points': 14, 'Bolt Flash': 6.0, 'White': 0.06,
                      'Kick Flash': 0.6, 'Threshold': 0.72, 'Far Glow': 0.8}
# (v32, round 5: "make the light rays/lines have more of a crt look ... a few variations that change the line
# preset effect": the streaks on a CRT's face; Storm Data (the lines broken into dashes), Storm Bolts (every line a
# jagged bolt), Storm Neon (thick neon tubes in two colours))
preset('DK_HYPERSTORM', 'Hyperspace Storm', 'Ducky 3D', 'LIGHT',
       'The light-speed jump through a storm on a CRT: dark, moody banks of cloud like a thunderhead right in front of '
       'you, lit from inside by lightning flashing on the kick and the snare; the streaks traced in scan lines and '
       'phosphor stripes, and among them jagged white bolts struck anew on every kick',
       look='HYPERSPACE', env='VOID', palette='STEEL', layers=HYPER_STORM_LAYERS,
       mat={'*': {'MX Accent': '#5f77c8', 'MX Hot': '#f2f5ff', 'MX CRT': 0.85}},
       rig=('DK_TUNNEL', dict(HYPER_STORM, dispersion=0.03)))
preset('DK_STORMDATA', 'Storm Data', 'Ducky 3D', 'LIGHT',
       'Hyperspace Storm with its streaks broken into data: every line a run of dashes racing at you through big '
       'banks of storm cloud, on a CRT, the lightning in the clouds flashing on the kick',
       look='HYPERSPACE', env='VOID', palette='STEEL', layers=dict(HYPER_STORM_LAYERS, **{'Points': 10}),
       mat={'*': {'MX Accent': '#6f8ae0', 'MX Hot': '#f2f5ff', 'MX CRT': 0.6, 'MX Dash': 1.0, 'MX Dashes': 9.0}},
       rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.03)))
preset('DK_STORMBOLTS', 'Storm Bolts', 'Ducky 3D', 'LIGHT',
       'Hyperspace Storm where the lines are lightning: every streak a jagged bolt zig-zagging toward you through '
       'big banks of storm cloud and struck anew on every kick, flashing white on the hits',
       look='HYPERSPACE', env='VOID', palette='STEEL',
       layers=dict(HYPER_STORM_LAYERS, **{'Streaks': 300, 'Bolts': 1.0, 'Jag': 0.55, 'Points': 18,
                                         'Bolt Flash': 4.0}),
       mat={'*': {'MX Accent': '#7a8fe0', 'MX Hot': '#f4f7ff', 'MX CRT': 0.4}},
       rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.02)))
# (v33, round 6: Storm Neon dropped)
# (v33, round 6 on Hyperspace Storm: "wow great work. can u make some variations with the hologram effects flying at
# the screen and more fog+clouds on this? do some variations with different preset effects. 11/10")
preset('DK_STORMHUD', 'Storm HUD', 'Ducky 3D', 'MOD_PARTICLES',
       'Hyperspace Storm with the hologram flying at you: the streaks and bolts converging through banks of cloud lit '
       'by lightning on the kick and the snare, and flat HUD tiles - frames, plus icons, quartered rings, lit panels '
       '- rushing at you out of the cloud, tumbling on the beat, lit by their band and flashing on the hits',
       look='STORM_HUD', env='VOID', palette='STEEL', rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.03)))
preset('DK_STORMGLITCH', 'Storm Glitch', 'Ducky 3D', 'LIGHT',
       'Hyperspace Storm through thicker cloud, torn up by the drums: slices on the kick, an RGB split on the snare, '
       'big pixels on the hats, a shake in the drop',
       look='HYPERSPACE', env='VOID', palette='STEEL', layers=HYPER_STORM_LAYERS,
       mat={'*': {'MX Accent': '#5f77c8', 'MX Hot': '#f2f5ff', 'MX CRT': 0.85}},
       rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.03)), vfx='GLITCH')
preset('DK_STORMIMPACT', 'Storm Impact', 'Ducky 3D', 'LIGHT',
       'Hyperspace Storm through thicker cloud hitting harder in the drop: a zoom blur and a flash of the exposure on '
       'every kick, a shake on the snare',
       look='HYPERSPACE', env='VOID', palette='STEEL', layers=HYPER_STORM_LAYERS,
       mat={'*': {'MX Accent': '#5f77c8', 'MX Hot': '#f2f5ff', 'MX CRT': 0.85}},
       rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.03)), vfx='IMPACT')
preset('DK_STORMKALEIDO', 'Storm Kaleido', 'Ducky 3D', 'LIGHT',
       'Hyperspace Storm through thicker cloud folded into a kaleidoscope that turns with the beat, the colours '
       'shifting on every bar',
       look='HYPERSPACE', env='VOID', palette='STEEL', layers=HYPER_STORM_LAYERS,
       mat={'*': {'MX Accent': '#5f77c8', 'MX Hot': '#f2f5ff', 'MX CRT': 0.85}},
       rig=('DK_TUNNEL', dict(STORM_CLOUDS, dispersion=0.03)), vfx='KALEIDO')
preset('DK_GREEBLE', 'Greeble Tube', 'Ducky 3D', 'MESH_CUBE',
       'Inside a square tube of dark sci-fi city: greebled blocks on all four walls turning slowly in a thin blue '
       'haze; every kick and snare lights the windows at the front and the wave of light races away down the walls, '
       'each block lit by its band, more windows in the drop',
       look='GREEBLE_TUBE', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 3000.0, 'ahead_at': 2.8, 'ahead_color': '#2a62ff', 'far_W': 0.0,
                          'haze': 0.01, 'haze_color': '#9fb6ff', 'haze_center': (0.0, 40.0, 0.4),
                          'haze_size': (5.0, 100.0, 5.0), 'look': 'AgX - Very High Contrast', 'gamma': 0.78}))
GREEBLE_RIG = ('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 3000.0, 'ahead_at': 2.8, 'ahead_color': '#2a62ff',
                             'far_W': 0.0, 'haze': 0.01, 'haze_color': '#9fb6ff', 'haze_center': (0.0, 40.0, 0.4),
                             'haze_size': (5.0, 100.0, 5.0), 'look': 'AgX - Very High Contrast', 'gamma': 0.78})
# (v31, round 4: "make the bricks inside the cubes move instead of the cubes themselves ... shape shifting with the
# beat like a rubix cube": the blocks stand still, their bricks snap into a new shape on every beat)
# (v32, round 5: "can we remove the glowing dots? or like the glowing cubes and sort of redo the lighting?": no lit
# windows, no blue light right ahead flooding the near blocks; a cold light far down the tube flashing on the kick,
# a warm rim on the snare and a cyan one on the hats from behind the camera, in a thin haze)
GREEBLE_PULSE_RIG = ('DK_TUNNEL', {
    'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 4200.0, 'far_color': '#dfe6ff', 'far_at': 30.0,
    'lights': ({'name': 'Kick', 'color': '#eef3ff', 'W': 3200.0, 'at': (0.0, 0.8, -7.0), 'ch': 'kick', 'rest': 0.2,
                'react': 1.6, 'radius': 0.9, 'fog': 0.5},
               {'name': 'Warm', 'color': '#ff8a3a', 'W': 1500.0, 'at': (-1.6, -1.0, 0.8), 'ch': 'snare', 'rest': 0.4,
                'react': 1.1, 'radius': 0.6, 'fog': 0.15},
               {'name': 'Cool', 'color': '#3ad0ff', 'W': 1100.0, 'at': (1.6, 1.0, 0.8), 'ch': 'hats', 'rest': 0.45,
                'react': 0.9, 'radius': 0.6, 'fog': 0.15}),
    'haze': 0.03, 'haze_color': '#b9c4dd', 'haze_center': (0.0, 40.0, 0.4), 'haze_size': (5.0, 100.0, 5.0),
    'look': 'AgX - High Contrast', 'exposure': 0.1, 'bloom': 0.3, 'threshold': 0.92})
preset('DK_GREEBLEPULSE', 'Greeble Pulse', 'Ducky 3D', 'MOD_BUILD',
       'The Greeble Tube shape-shifting on the beat, lit like a film set: dark brick-panelled blocks standing still '
       'on the walls while their bricks snap in and out into a new shape on every beat like a Rubik\'s cube turning; '
       'a cold light far down the tube flashing on the kick through a thin haze, a warm rim on the snare and a cyan '
       'one on the hats',
       look='GREEBLE_TUBE', env='VOID', palette='STEEL', rig=GREEBLE_PULSE_RIG,
       # (v33, round 6: "can we have the individual tiles move uniquely a bit more? also can we push out the walls or
       # make them more random? they look a bit flat an repetitive": each block shifting at its own moment, half
       # again as far; the blocks standing out of their walls their own way, leaning each its own way, more of them,
       # their sizes more mixed)
       layers={'Shape Shift': 2.4, 'Shift Every (beats)': 1.0, 'Shift Ease': 4.0, 'Hit Shift': 0.8,
               'Shift Spread': 0.6, 'Wall Jitter': 0.6, 'Tilt Jitter': 32.0, 'Size Jitter': 0.6, 'Blocks': 190,
               'Width': 5.4,
               'Spin (turns per bar)': 0.0, 'Kick Nudge': 0.0, 'Windows': 0.0, 'Hit Windows': 0.0,
               'Drop Windows': 0.0},
       mat={'*': {'MX Metal': '#3b3d44', 'MX Roughness': 0.36}})
preset('DK_RINGTUNNEL', 'Ring Tunnel', 'Ducky 3D', 'MESH_TORUS',
       'A hyper-wide view down a tunnel of hairline rings of light, each ring a moment of the song with its spectrum '
       'round it - the song receding into the dark; every kick and snare a bright ring born at the front that flies '
       'away down it, the bass bending the far end',
       look='RING_TUNNEL', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.0, 'look': 'AgX - Punchy',
                          'bloom': 0.7, 'threshold': 0.6}))
RING_RIG = ('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.0, 'look': 'AgX - Punchy',
                          'bloom': 0.7, 'threshold': 0.6})
preset('DK_RINGRUSH', 'Ring Rush', 'Ducky 3D', 'FF',
       'The Ring Tunnel rushing at you: the rings of light flying toward the camera four times as fast, the song '
       'receding into the dark hole at the centre, every kick and snare a bright ring born at the front',
       look='RING_TUNNEL', env='VOID', palette='STEEL', rig=RING_RIG, layers={'Speed (rings per beat)': 16.0})
preset('DK_RINGSURGE', 'Ring Surge', 'Ducky 3D', 'TRACKING_FORWARDS',
       'The Ring Tunnel surging on the beat: the rings flown at you three times as fast, each beat a lunge toward '
       'the centre hole that glides on, every kick and snare a bright ring born at the front',
       look='RING_TUNNEL', env='VOID', palette='STEEL', rig=RING_RIG,
       layers={'Speed (rings per beat)': 12.0, 'Ease': 3.0})
# (v31, round 4 on Ring Rush: "a version of this that goes faster and has corners that turn at 90% angles for a full
# cube loop? ... adding the clouds/fog to a variant")
# (v32, round 5: "the tunnel seems to be slightly transparent so u can sort of see the turn ... have the turn happen
# a lot faster and have movement through the tunnel a lot faster ... the 4 turns should line up on the bpm beats";
# the loop "very weird ... smooth it out": a black sleeve behind the rings; half as fast again, every straight and
# its turn one bar, the turn starting on the bar's first beat and taking half a beat (the loop a beat, eased to meet
# the straights), the straights flown at an even speed)
RING_CORNERS = {'Speed (rings per beat)': 36.0, 'Corners': 1.0, 'Corner Radius': 6.5, 'Corner Every (beats)': 4.0,
                'Turn Beats': 0.5, 'Sleeve': 1.0, 'Bass Sway': 0.0, 'Fade (m)': 24.0, 'Ease': 1.0}
preset('DK_RINGCORNERS', 'Ring Corners', 'Ducky 3D', 'MESH_PLANE',
       'Ring Rush faster round a square loop: a solid tunnel of rings of light whipping round a sharp 90-degree '
       'corner on the first beat of every bar - four corners, four bars, back to the start - every kick and snare a '
       'bright ring born at the front',
       look='RING_TUNNEL', env='VOID', palette='STEEL', rig=RING_RIG, layers=RING_CORNERS)
preset('DK_RINGLOOP', 'Ring Loop', 'Ducky 3D', 'LOOP_FORWARDS',
       'The square loop on end: a solid ring tunnel climbing round four 90-degree corners - up, over, down and back '
       'along the floor - one on every bar, each turn a smooth beat long, every kick and snare a bright ring born at '
       'the front',
       look='RING_TUNNEL', env='VOID', palette='STEEL', rig=RING_RIG,
       layers=dict(RING_CORNERS, **{'Turn Up': 1.0, 'Turn Beats': 1.0, 'Speed (rings per beat)': 32.0}))
preset('DK_RINGFOG', 'Ring Fog', 'Ducky 3D', 'OUTLINER_OB_VOLUME',
       'Ring Rush through cloud: the rings of light flying at you through banks of mist lit by them in blue and '
       'violet, glowing brighter on the kick, the song receding into the fog at the centre',
       look='RING_TUNNEL', env='VOID', palette='STEEL', layers={'Speed (rings per beat)': 16.0},
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.045, 'haze_color': '#c9d4ff',
                          'haze_center': (0.0, 22.0, 0.4), 'haze_size': (14.0, 50.0, 14.0), 'clouds': 0.85,
                          'cloud_scale': 0.07, 'cloud_cover': 0.45, 'cloud_glow': 0.22, 'cloud_color': '#5a4dff',
                          'cloud_flow': 16.0, 'look': 'AgX - Punchy', 'bloom': 0.7, 'threshold': 0.6}))
# (v33, round 6 on Ring Corners - with the cameras "the gold standard ... variations based on this motion and tunnel
# movement ... a dirt tunnel with random bone piles ... a cloud tunnel like things ... a hologram crt cylinder
# tunnel like this": the same tunnel and corners, the sleeve in a surface of its own)
preset('DK_BONETUNNEL', 'Bone Tunnel', 'Ducky 3D', 'MOD_BUILD',
       'A dirt hole under the earth: crawled down a narrow burrow of damp earth and stones, its lumpy walls wandering '
       'at random - never the same bend twice - roots hanging from the roof swaying on the bass, piles of bones with a '
       'skull on top on its floor, the cracks in the earth glowing ember as the hits race down them, the hole shaken '
       'on the kick, a torch riding with you flickering on it, a lurch forward on every beat',
       look='BONE_TUNNEL', env='VOID', palette='EMBER',
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 260.0, 'ahead_at': 5.0, 'ahead_color': '#ff7a2a', 'far_W': 0.0,
                          'lights': ({'name': 'Torch', 'color': '#ffc390', 'W': 220.0, 'at': (0.25, 0.05, -0.2),
                                      'ch': 'kick', 'rest': 0.8, 'react': 0.45, 'radius': 0.06, 'fog': 0.1},),
                          'haze': 0.03, 'haze_color': '#9a8a78', 'haze_center': (0.0, 20.0, 0.4),
                          'haze_size': (14.0, 50.0, 14.0), 'look': 'AgX - Medium High Contrast', 'bloom': 0.3,
                          'threshold': 0.9, 'exposure': 0.1}))
preset('DK_CLOUDTUNNEL', 'Cloud Tunnel', 'Ducky 3D', 'OUTLINER_OB_VOLUME',
       'Ring Corners through cloud: flown fast round a sharp corner on the first beat of every bar down a tunnel of '
       'billowing cloud, three walls of it deep violet to pale blue, lit from within by the light the music sends '
       'down it - every hit a flare racing away through the billows - the hairline rings still marking the way',
       look='CLOUD_TUNNEL', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.05, 'haze_color': '#c9d0ff',
                          'haze_center': (0.0, 20.0, 0.4), 'haze_size': (14.0, 50.0, 14.0), 'clouds': 0.9,
                          'cloud_scale': 0.1, 'cloud_cover': 0.55, 'cloud_glow': 0.2, 'cloud_color': '#5a4dff',
                          'cloud_flow': 6.0, 'look': 'AgX - Punchy', 'bloom': 0.6, 'threshold': 0.7}))
preset('DK_HUDCYL', 'HUD Cylinder', 'Ducky 3D', 'MESH_CYLINDER',
       'Ring Corners as a hologram on a tube: flown fast round a sharp corner on the first beat of every bar down a '
       'see-through cylinder drawn as his HUD - grid lines, plus icons, quartered rings and lit panels - the hits '
       'racing down it as light, the spectrum round it lighting the rings and panels, on a gritty CRT',
       look='HUD_CYLINDER', env='VOID', palette='STEEL',
       rig=('DK_TUNNEL', {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'haze': 0.0, 'look': 'AgX - Punchy',
                          'glare': 'Ghosts', 'bloom': 0.55, 'threshold': 0.7, 'dispersion': 0.015}),
       vfx='CRT_GRIT')
preset('DK_HEX', 'Hex Tunnel', 'Ducky 3D', 'MESH_CYLINDER',
       'Flying between three tubes of dark honeycomb panels framed by golden rims, blue light in the haze; every kick '
       'and snare a ring of lit rims born at the front that races down the tubes into the depth, the whole honeycomb '
       'lit in the drop',
       look='HEX_TUNNEL', env='VOID', palette='EMBER',
       rig=('DK_TUNNEL', {'lens_W': 60.0, 'lens_color': '#2f6bff', 'ahead_W': 1500.0, 'ahead_at': 7.0,
                          'ahead_color': '#2f6bff', 'far_W': 6000.0, 'far_color': '#2f6bff', 'far_at': 30.0,
                          'haze': 0.02, 'haze_color': '#c9d6ff', 'haze_center': (0.0, 40.0, 0.4),
                          'haze_size': (16.0, 100.0, 16.0), 'look': 'AgX - Very High Contrast'}))
# v30: more of his tutorials - his HUD fly-through, his cable bundle and his isoline landscape - the music driving
# the light through each
HUD_RIG = ('DK_VOID', {'haze': 0.006, 'haze_center': (0.0, 40.0, 0.4), 'haze_size': (30.0, 90.0, 20.0),
                       'glare': 'Ghosts', 'bloom': 0.5, 'threshold': 0.8, 'exposure': -0.2, 'dispersion': 0.012})
preset('DK_HUDTUNNEL', 'HUD Tunnel', 'Ducky 3D', 'MESH_GRID',
       'His HUD fly-through: see-through walls of fine blue grid lines, plus icons and quartered rings flying toward '
       'you while the tunnel rolls; every kick and snare lighting the walls in sight on the beat, its light trailing '
       'away down the far ones, the rings clicking round on the beat',
       look='HUD_TUNNEL', env='VOID', palette='STEEL', rig=HUD_RIG)
preset('DK_HUDOPEN', 'HUD Tunnel Open', 'Ducky 3D', 'MESH_CIRCLE',
       'The HUD fly-through with a round hole through the middle of every wall: a tunnel of HUD walls to look down, '
       'every hit lighting the walls on the beat (v31: all of them in sight at once), its light trailing away into '
       'the dark',
       look='HUD_TUNNEL', env='VOID', palette='STEEL', layers={'Open Middle': 16.0, 'Light From': 40.0}, rig=HUD_RIG)
# (v32, round 5: HUD Fly-Through dropped - "not quite it")
# (v32, round 5 on HUD Tunnel: "still not flying directly through the huds": walls the size of gates with a hole in
# their middle, coming every two beats, flown straight through; on HUD Tunnel Open: "fuse this one with the cables
# ... some other variations ... like maybe clouds")
# (v33, round 6: HUD Gates dropped)
preset('DK_HUDCLOUDS', 'HUD Clouds', 'Ducky 3D', 'OUTLINER_OB_VOLUME',
       'HUD Tunnel Open through thick cloud: the walls with their round hole flying at you out of big drifting banks '
       'of blue cloud that fly with them, glowing brighter on the kick',
       look='HUD_TUNNEL', env='VOID', palette='STEEL', layers={'Open Middle': 16.0, 'Light From': 40.0},
       # (v33, round 6: "can we crank up the clouds a lot": all of the air cloud, twice as big and more of it,
       # brighter, a deeper blue so the banks keep their shape)
       rig=('DK_VOID', {'haze': 0.04, 'haze_color': '#7f98d0', 'haze_center': (0.0, 30.0, 0.4),
                        'haze_size': (30.0, 70.0, 20.0), 'clouds': 1.0, 'cloud_scale': 0.07, 'cloud_cover': 0.58,
                        'cloud_glow': 0.12, 'cloud_color': '#2448b0', 'cloud_flow': 2.5, 'glare': 'Ghosts',
                        'bloom': 0.55, 'threshold': 0.8, 'exposure': -0.2, 'dispersion': 0.012}))
FIBRE_MOVE = {'Glass': 1.0, 'Rest': 0.3, 'Band Glow': 0.5, 'Sway': 0.45, 'Sway Scale': 0.12, 'Sway Speed': 0.12,
              'Bass Swell': 1.1, 'Kick Wave': 0.5, 'Bulge Soft': 3.0, 'Hit Glow': 3.5}
FIBRE_HOLO = {'MX Accent': '#2f8bff', 'MX Hot': '#e0f2ff', 'MX Glass': '#06122a', 'MX Base Glow': 0.3, 'MX Glow': 2.6}
preset('DK_FIBERHUD', 'Fibre HUD', 'Ducky 3D', 'LIGHTPROBE_PLANE',
       'The HUD tunnel threaded with optic fibres: see-through HUD walls with a round hole down the middle flying at '
       'you, and under the floor and over the ceiling sheets of glass fibres running away down the tunnel - every '
       'kick and snare a dash of cyan light born at your feet racing away into the depth, the walls glowing on the '
       'hit',
       look='FIBER_HUD', env='VOID', palette='STEEL', rig=HUD_RIG,
       # (v33, round 6: "can we make the lines the same color/style as the hologram items? can we also make move/
       # react to the beats with mesh movement as well maybe?": the fibres all glass glowing the HUD's blue between
       # the hits too, and waving: the bass swelling them, every kick a big bulge rolling down them)
       layers={'Fibres Floor': FIBRE_MOVE, 'Fibres Ceiling': FIBRE_MOVE},
       mat={'Fibres Floor': FIBRE_HOLO, 'Fibres Ceiling': FIBRE_HOLO})
preset('DK_CABLES', 'Cable Bundle', 'Ducky 3D', 'OUTLINER_DATA_CURVES',
       'His fake-simulation cable bundle: shiny ribbed black cables and glass ones undulating like cloth all the '
       'time; the music runs down the glass cables as golden light - every kick and snare a dash racing down them, '
       'every kick a bulge travelling down the bundle',
       look='CABLE_BUNDLE', env='VOID', palette='GOLD', rig=('DK_STUDIO', {'ground': False}))
preset('DK_CABLEWAVE', 'Cable Wave', 'Ducky 3D', 'MOD_WAVE',
       'The cable bundle in long slow waves like a flag in the wind, the bass swelling them and every kick sending a '
       'big bulge down the bundle with its dash of light',
       look='CABLE_BUNDLE', env='VOID', palette='GOLD',
       layers={'Sway': 1.1, 'Sway Scale': 0.12, 'Sway Speed': 0.09, 'Bass Swell': 1.0, 'Kick Wave': 0.45},
       rig=('DK_STUDIO', {'ground': False}))
preset('DK_ISOLINES', 'Isoline Terrain', 'Ducky 3D', 'RNDCURVE',
       'His hologram landscape: flying low over a land drawn only by contour lines in two flickering blues, its '
       'hilltops glowing orange - the land is the song, the music still to come rising ahead as ridges that arrive '
       'under you as they play, the front flashing on every hit',
       look='HOLO_TERRAIN', env='VOID', palette='STEEL',
       rig=('DK_VOID', {'haze': 0.008, 'haze_center': (0.0, 50.0, 0.0), 'haze_size': (60.0, 110.0, 20.0),
                        'bloom': 0.5, 'threshold': 0.8, 'dispersion': 0.012, 'jitter': True}))
# (v31, round 4 on Isoline Terrain: "other variants with the similar terrain style? maybe do something trippy with a
# tunnel terrain?")
preset('DK_ISOTUNNEL', 'Isoline Tunnel', 'Ducky 3D', 'MOD_CURVE',
       'His hologram landscape curled into a twisting tunnel round you: mountains of thin magenta and cyan contour '
       'lines on every side spiralling past, their hilltops glowing orange - the song still to come reaching in '
       'toward you as ridges, every line flashing and the tunnel closing in on the hit',
       look='ISO_TUNNEL', env='VOID', palette='STEEL',
       rig=('DK_VOID', {'haze': 0.006, 'haze_center': (0.0, 45.0, 0.4), 'haze_size': (20.0, 100.0, 20.0),
                        'bloom': 0.55, 'threshold': 0.8, 'dispersion': 0.02, 'jitter': True}))
preset('DK_ISOCANYON', 'Isoline Canyon', 'Ducky 3D', 'IPO_EASE_IN_OUT',
       'The isoline land as a deep canyon flown fast and low: steep contour-lined walls rising on both sides with '
       'the lows, the highs rippling the narrow floor, every line flashing and the whole canyon jumping on the hit',
       look='HOLO_TERRAIN', env='VOID', palette='STEEL',
       layers={'Valley': 4.5, 'Relief': 8.0, 'Hill Scale': 0.05, 'Song Height': 7.0, 'Speed (m/s)': 11.0,
               'Kick Lift': 0.8, 'Beat Pulse': 1.0, 'Hit Glow': 0.9, 'Width': 56.0, 'Floor': 0.0},
       # (v32, round 5: "remove the very bottom most layer of the repeating cubes and then just have the terrain")
       # (the steep walls stack many lines: fewer a metre and a lower glow keep them from blooming into a white
       # sheet - its poster's mean 0.47 with 15 % near white before, 0.26 and 1.8 % now, like Isoline Terrain's)
       mat={'*': {'MX Lines': 1.3, 'MX Glow': 0.9}},
       cam={'height': 2.2, 'target_z': -0.4, 'lens': 20.0},
       rig=('DK_VOID', {'haze': 0.01, 'haze_center': (0.0, 50.0, 0.0), 'haze_size': (60.0, 110.0, 24.0),
                        'bloom': 0.5, 'threshold': 0.8, 'dispersion': 0.012, 'jitter': True}))
# (v32, round 5 on Isoline Terrain: "simple variations of the terrain"; on Isoline Tunnel: "holy cow ... can u fuse
# more presets like this???")
ISO_VOID = {'haze': 0.008, 'haze_center': (0.0, 50.0, 0.0), 'haze_size': (60.0, 110.0, 20.0), 'bloom': 0.5,
            'threshold': 0.8, 'dispersion': 0.012, 'jitter': True}
preset('DK_ISODUNES', 'Isoline Dunes', 'Ducky 3D', 'RNDCURVE',
       'The isoline land as gentle dunes: low rolling ridges drawn in amber and gold contour lines over the dark, '
       'the song still to come swelling ahead and rolling under you, every line warming on the hit',
       look='HOLO_TERRAIN', env='VOID', palette='EMBER',
       layers={'Relief': 2.0, 'Hill Scale': 0.05, 'Valley': 5.0, 'Song Height': 2.4, 'Speed (m/s)': 7.0,
               'Floor': 0.0},
       mat={'*': {'MX Accent': '#ff9a2e', 'MX Hot': '#fff3dc', 'MX Cool': '#ffcf6a', 'MX Fire': '#ff5a1e',
                  'MX Lines': 1.6, 'MX Line': 0.03, 'MX Hill': 0.0, 'MX Glow': 1.0}},
       rig=('DK_VOID', ISO_VOID))
preset('DK_ISOPEAKS', 'Isoline Peaks', 'Ducky 3D', 'RNDCURVE',
       'The isoline land as sharp ice peaks flown fast: tall jagged mountains drawn in icy white and blue lines, the '
       'music still to come rising in spires that rush under you, their tops glowing on the hit, on a gritty CRT',
       look='HOLO_TERRAIN', env='VOID', palette='STEEL',
       layers={'Relief': 9.0, 'Hill Scale': 0.1, 'Valley': 6.0, 'Song Height': 4.0, 'Speed (m/s)': 16.0,
               'Floor': 0.0},
       mat={'*': {'MX Accent': '#5aa8ff', 'MX Hot': '#ffffff', 'MX Cool': '#bfe6ff', 'MX Lines': 1.6, 'MX Line': 0.03,
                  'MX Glow': 0.9}},
       cam={'height': 4.5}, rig=('DK_VOID', ISO_VOID), vfx='CRT_GRIT')
preset('DK_ISOEMBER', 'Isoline Ember', 'Ducky 3D', 'RNDCURVE',
       'The isoline land in lava: contour lines glowing red and orange like cooling magma, white-hot on the hits, the '
       'ridges of the song still to come rolling in under you, on a gritty CRT',
       look='HOLO_TERRAIN', env='VOID', palette='EMBER',
       layers={'Floor': 0.0},
       mat={'*': {'MX Accent': '#ff3a12', 'MX Hot': '#ffe8c8', 'MX Cool': '#ff8a2a', 'MX Fire': '#ffd23a'}},
       rig=('DK_VOID', ISO_VOID), vfx='CRT_GRIT')
preset('DK_ISOVORTEX', 'Isoline Vortex', 'Ducky 3D', 'MOD_CURVE',
       'The isoline tunnel wound into a vortex: the magenta and cyan land twisting round you three times as hard and '
       'rolling with the bars, the ridges of the song still to come spiralling in, the tunnel closing in on the hit',
       look='ISO_TUNNEL', env='VOID', palette='STEEL',
       layers={'Twist (turns per 100 m)': 2.0, 'Roll (turns per bar)': 0.0625, 'Speed (m/s)': 11.0,
               'Kick Lift': 0.4},
       rig=('DK_VOID', {'haze': 0.006, 'haze_center': (0.0, 45.0, 0.4), 'haze_size': (20.0, 100.0, 20.0),
                        'bloom': 0.55, 'threshold': 0.8, 'dispersion': 0.025, 'jitter': True}))
# (v33, round 6: "can we cut off the hud so that its circular and just sits in the center of the screen? when the
# beat hits can square tiles of the hud shoot out from the circle hud": one round HUD with a hole in its middle
# standing ahead in the middle of the frame, a new few of its cells shooting out on every beat)
preset('DK_ISOGATES', 'Isoline Gates', 'Ducky 3D', 'SELECT_SUBTRACT',
       'A round HUD in the isoline tunnel: a disc of cyan HUD cells with a hole in its middle standing ahead in the '
       'middle of the frame while the twisting magenta land flies past round it - on every beat a new few of its '
       'square cells shooting out toward you and fading, its grid lit on the hit, the land closing in on the kick',
       look='ISO_HUD', env='VOID', palette='STEEL',
       layers={'HUD Gates': {'Walls': 2, 'Spacing': 1000.0, 'Speed (walls per beat)': 0.0, 'Near End': 16.0,
                             'Near Fade': 0.0, 'Width': 12.0, 'Height': 12.0, 'Columns': 22, 'Rows': 22,
                             'Open Middle': 2.6, 'Round': 10.0, 'Burst': 7.0, 'Burst Share': 0.1,
                             'Light From': 16.0, 'Fade (m)': 200.0, 'Roll (turns per bar)': 0.03125,
                             'Rings': 0.1, 'Panels': 0.06}},
       mat={'Isoline Tunnel': {'MX Glow': 1.2, 'MX Hill': 0.12}},
       rig=('DK_VOID', {'haze': 0.006, 'haze_center': (0.0, 45.0, 0.4), 'haze_size': (20.0, 100.0, 20.0),
                        'glare': 'Ghosts', 'bloom': 0.55, 'threshold': 0.8, 'dispersion': 0.02}))
# (v33, round 6 on Isoline Canyon: "another gold standard ... other variations of objects or things like lightning or
# broken shards flying or just objects outlined that react like this in the crt outline? try to do a batch": the
# canyon's look as a surface - CRT Outline: contour lines in magenta and cyan, the outline, orange tops, a flash on
# the kick - worn by shards flying at you, the greeble city, the shard rings, the lattice and the honeycomb; the
# lightning in the canyon's colours)
CANYON = {'MX Accent': '#ff2fd0', 'MX Hot': '#fff0fb', 'MX Cool': '#2ff0ff', 'MX Fire': '#ffb02e'}
# (v34, round 7 on Contour City and Rings: "a more crt look ... the dull muted blue color tones instead")
MUTED_BLUE = {'MX Accent': '#5f7fa3', 'MX Hot': '#aabdd2', 'MX Cool': '#34506e', 'MX Fire': '#8299b3'}
preset('DK_ISOSHARDS', 'Contour Shards', 'Ducky 3D', 'MOD_EXPLODE',
       'Broken shards flying at you in the canyon\'s CRT outline: hundreds of jagged flat shards rushing out of the '
       'dark, tumbling on the beat and pushed out on the kick, drawn only by their contour lines in magenta and cyan '
       'and their outlines, white-hot where their band is loud, every hit flashing them as it races away',
       look='SHARD_FIELD', env='VOID', palette='STEEL', rig=('DK_VOID', ISO_VOID))
preset('DK_ISOCITY', 'Contour City', 'Ducky 3D', 'MESH_CUBE',
       'The greeble city tube drawn in the canyon\'s CRT outline on a curved tube: the blocks on all four walls only '
       'their contour lines and edges in dull, muted slate blues, their bricks snapping in and out into a new shape on '
       'every beat, pale where their band is loud, glowing on the kick, nothing under them but the dark (round 8: '
       '"remove that floor") - heavy scan lines and a grille, soft focus',
       look='GREEBLE_TUBE', env='VOID', palette='STEEL', surface='CONTOUR_SOLID',
       layers={'Shape Shift': 1.6, 'Shift Every (beats)': 1.0, 'Shift Ease': 4.0, 'Hit Shift': 0.6,
               'Spin (turns per bar)': 0.0, 'Kick Nudge': 0.0, 'Floor': 0.0},
       mat={'*': dict(MUTED_BLUE, **{'MX Lines': 3.0, 'MX Line': 0.02, 'MX Outline': 0.15, 'MX Glow': 1.2})},
       rig=('DK_VOID', ISO_VOID), vfx='CRT_BLUE')
preset('DK_ISORINGS', 'Contour Rings', 'Ducky 3D', 'MESH_TORUS',
       'The shattered ring orbit in the canyon\'s CRT outline on a curved tube: flying round between broken rings '
       'whose shards are drawn only by contour lines and outlines in dull, muted slate blues, each ring clicking round '
       'on the beat, the shards pushed out and glowing on every hit - heavy scan lines and a grille, soft focus',
       look='SHARD_RINGS', env='VOID', palette='STEEL', surface='CONTOUR_SOLID', layers={'Kick Push': 0.45},
       mat={'*': dict(MUTED_BLUE, **{'MX Lines': 9.0, 'MX Line': 0.015, 'MX Outline': 1.2, 'MX Glow': 4.0})},
       rig=('DK_VOID', ISO_VOID), vfx='CRT_BLUE')
preset('DK_ISOLATTICE', 'Contour Lattice', 'Ducky 3D', 'MOD_WIREFRAME',
       'The lattice tunnel in the canyon\'s CRT outline: its bony webs drawn only by contour lines in magenta and '
       'cyan, wringing round you on the beat, every kick a jolt racing into the depth as a flash of the lines',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL', surface='CONTOUR_SOLID',
       layers={'Beat Twist': 9.0, 'Kick Twist': 5.0, 'Twist Ease': 3.0},
       mat={'*': dict(CANYON, **{'MX Lines': 7.0, 'MX Line': 0.015, 'MX Outline': 1.4, 'MX Glow': 4.0})},
       rig=('DK_VOID', ISO_VOID))
preset('DK_ISOHEX', 'Contour Hex', 'Ducky 3D', 'MESH_CYLINDER',
       'The honeycomb tunnel in the canyon\'s CRT outline: three tubes of hexagon panels drawn only by their '
       'contour lines and rims in magenta and cyan, turning against each other, every hit a flash racing down them',
       look='HEX_TUNNEL', env='VOID', palette='STEEL', surface='CONTOUR_SOLID',
       mat={'*': dict(CANYON, **{'MX Lines': 8.0, 'MX Line': 0.015, 'MX Outline': 1.2, 'MX Glow': 3.5})},
       rig=('DK_VOID', ISO_VOID))
preset('DK_ISOBOLTS', 'Contour Bolts', 'Ducky 3D', 'LIGHT',
       'Lightning in the canyon\'s colours: every streak of the light-speed jump a jagged bolt in magenta, cyan and '
       'orange zig-zagging toward you on a CRT, struck anew on every kick and flashing white on the hits',
       look='HYPERSPACE', env='VOID', palette='STEEL',
       layers={'Streaks': 300, 'Bolts': 1.0, 'Jag': 0.55, 'Points': 18, 'Bolt Flash': 4.0, 'White': 0.05,
               'Kick Flash': 0.8, 'Threshold': 0.72, 'Far Glow': 0.6},
       mat={'*': {'MX Accent': '#ff2fd0', 'MX Hot': '#2ff0ff', 'MX Fire': '#ffb02e', 'MX CRT': 0.8}},
       rig=('DK_VOID', ISO_VOID))
# v31: more of his tutorials - his 2019 wavy tile flight (W9eAVW4G8ws), the music lighting its tiles as it plays
# (v32, round 5 on both: "give these tiles that crt look ... speed up the movement and try some variants with
# differing levels of fog/clouds ... and maybe some other hud assets sprinkled in": every glowing tile a small CRT
# screen (the surface's CRT), three times as fast; Tile Surge with HUD readouts on a share of its screens; the flight
# in haze, in fog and through cloud)
TILE_VOID = {'haze': 0.004, 'haze_center': (0.0, 20.0, 0.4), 'haze_size': (20.0, 50.0, 8.0), 'bloom': 0.6,
             'threshold': 0.8, 'dispersion': 0.02}
TILE_CRT = {'*': {'MX CRT': 1.0, 'MX Glow': 3.6}}
preset('DK_WAVYTILES', 'Wavy Tiles', 'Ducky 3D', 'MOD_OCEAN',
       'His infinite tile flight on CRT screens: skimming fast between a floor and a ceiling of dark glossy tiles '
       'swelling in soft waves, lit only by a few glowing screens in blue and orange - scan lines and phosphor '
       'stripes in a dark bezel - each shining with its band as it plays, every kick flashing a new few and sending '
       'a ripple out across the tiles from right under you',
       look='WAVY_TILES', env='VOID', palette='STEEL', layers={'Speed (tiles per beat)': 1.5, 'Glowing': 0.07},
       mat=TILE_CRT, rig=('DK_VOID', TILE_VOID))
preset('DK_TILESURGE', 'Tile Surge', 'Ducky 3D', 'MOD_DISPLACE',
       'The tile flight driven harder, its screens showing readouts: bigger, faster swells the bass lifts higher, '
       'every kick a tall ripple racing out from under you and twice as many screens flashing, mostly orange, a '
       'third of them drawing a HUD - a ring, a crosshair, level bars, a waveform - flown fast and rolling slowly '
       'round you',
       look='WAVY_TILES', env='VOID', palette='STEEL',
       layers={'Swell': 0.55, 'Swell Speed': 0.2, 'Bass Swell': 1.3, 'Kick Ripple': 0.9, 'Ripple Speed': 16.0,
               'Kick Tiles': 0.1, 'Kick Glow': 2.6, 'Orange': 0.6, 'Speed (tiles per beat)': 2.5,
               'Roll (turns per bar)': 0.03125, 'HUD Tiles': 0.35, 'Glowing': 0.08},
       mat=TILE_CRT, rig=('DK_VOID', dict(TILE_VOID, dispersion=0.025)))
preset('DK_TILEHAZE', 'Tile Haze', 'Ducky 3D', 'MOD_OCEAN',
       'The CRT tile flight in a glowing haze: the air between the floor and the ceiling a soft blue mist, the far '
       'tiles melting into it, the haze brightening on the kick, every kick a ripple and a few new screens',
       look='WAVY_TILES', env='VOID', palette='STEEL',
       layers={'Speed (tiles per beat)': 1.5, 'Glowing': 0.08, 'HUD Tiles': 0.15},
       # (v33, round 6: "can we crank up the haze a lot": the air three times as thick and glowing a soft blue of
       # its own - an emitter doesn't light the air in EEVEE - brighter on the kick)
       mat=TILE_CRT, rig=('DK_VOID', dict(TILE_VOID, haze=0.035, haze_color='#9fb4ff',
                                          haze_center=(0.0, 26.0, 0.5), haze_size=(24.0, 60.0, 6.0), clouds=0.8,
                                          cloud_cover=1.0, cloud_scale=0.2, cloud_glow=0.05, cloud_color='#4a6ad8',
                                          cloud_flow=1.5)))
preset('DK_TILEFOG', 'Tile Fog', 'Ducky 3D', 'MOD_OCEAN',
       'The CRT tile flight in thick fog: slow grey-blue banks of it between the floor and the ceiling, only the '
       'nearest screens sharp, their glow blooming through it, every kick lighting the fog up',
       look='WAVY_TILES', env='VOID', palette='STEEL',
       layers={'Speed (tiles per beat)': 1.8, 'Glowing': 0.1, 'HUD Tiles': 0.2, 'Kick Glow': 3.6},
       mat=dict(TILE_CRT, **{'*': {'MX CRT': 1.0, 'MX Glow': 4.6}}),
       # (v33, round 6: "can we crank up the fog a lot": the fog four times as thick, glowing grey-blue of its own
       # in slow banks, brighter on the kick)
       rig=('DK_VOID', dict(TILE_VOID, haze=0.09, haze_color='#b6c2dc', haze_center=(0.0, 26.0, 0.5),
                            haze_size=(24.0, 60.0, 6.0), bloom=0.85, clouds=0.9, cloud_cover=0.85,
                            cloud_scale=0.15, cloud_glow=0.09, cloud_color='#45577f', cloud_flow=1.5)))
preset('DK_TILECLOUDS', 'Tile Clouds', 'Ducky 3D', 'MOD_OCEAN',
       'The CRT tile flight through cloud: banks of dark cloud drifting between the floor and the ceiling and flying '
       'at you with the tiles, lit from inside by the glowing screens and brighter on the kick',
       look='WAVY_TILES', env='VOID', palette='STEEL',
       layers={'Speed (tiles per beat)': 1.5, 'Glowing': 0.09, 'HUD Tiles': 0.15},
       mat=TILE_CRT, rig=('DK_VOID', dict(TILE_VOID, haze=0.05, haze_color='#8f9cbc', haze_center=(0.0, 26.0, 0.5),
                                          haze_size=(24.0, 60.0, 6.0), clouds=0.85, cloud_scale=0.09,
                                          cloud_cover=0.5, cloud_glow=0.06, cloud_color='#33467a',
                                          cloud_flow=1.5)))
# v32: two more of his tutorials - his crackle plates (NOsImPUo1Vk) and his shattered ring orbit (KyTXFZGgtDM)
CRACKLE_RIG = {'offset': (0.0, 0.0, 2.2), 'color': '#d2e2ff', 'core_W': 700.0, 'core_react': 0.8, 'haze': 0.01,
               'haze_size': (60.0, 60.0, 8.0), 'radial': False}
preset('DK_PLATES', 'Crackle Plates', 'Ducky 3D', 'TEXTURE',
       'His crackle plates reworked (round 6): a plain of smoked glass plates, partly see-through, flown round low - '
       'the seams glowing CRT blue with scan lines round the middle, breathing with the bass, HUD rings and plusses on '
       'a share of the plates - every hit a ring of light running out through the seams and a few plates flashing '
       'their marks',
       look='CRACKLE_PLAIN', env='VOID', palette='STEEL', surface='CRACKLE_HUD',
       mat={'*': {'MX Accent': '#2f8bff', 'MX Hot': '#e0f2ff', 'MX Glow': 2.4}},
       rig=('DK_CORE', dict(CRACKLE_RIG, color='#9fc8ff', core_W=500.0)))
# (v33, round 6: Crackle Ice dropped)
SHARD_LIGHTS = ({'name': 'Blue', 'color': '#2f6bff', 'W': 90.0, 'at': (0.0, 0.0, -3.5), 'ch': 'kick', 'rest': 0.7,
                 'react': 0.6, 'radius': 0.3},
                {'name': 'Red', 'color': '#ff2a1a', 'W': 45.0, 'at': (0.0, 0.0, 2.0), 'ch': 'snare', 'rest': 0.7,
                 'react': 0.6, 'radius': 0.3})
SHARD_RIG = {'lens_W': 0.0, 'ahead_W': 0.0, 'far_W': 0.0, 'lights': SHARD_LIGHTS, 'haze': 0.003,
             'haze_center': (-4.5, 0.0, 0.4), 'haze_size': (30.0, 30.0, 12.0), 'glare': 'Streaks', 'bloom': 0.25,
             'look': 'AgX - Medium High Contrast'}
# (v33, round 6: Shard Rings dropped)
preset('DK_SHARDCLOUD', 'Shard Clouds', 'Ducky 3D', 'MOD_EXPLODE',
       'The shard rings in a storm cloud in wo1fs\' steel tube: dark cloud drifting between the broken rings, lit by '
       'the lights riding with you and flaring on the hit, the shards pushed out on every kick - near mono under a '
       'cold teal-grey, scan lines, grille and grain, a flash on the kick',
       look='SHARD_RINGS', env='VOID', palette='STEEL', layers={'Kick Push': 0.4, 'Bars per Lap': 12.0},
       rig=('DK_TUNNEL', dict(SHARD_RIG, haze=0.02, haze_color='#aab8d6', clouds=0.7, cloud_scale=0.12,
                              cloud_cover=0.45, cloud_glow=0.04, cloud_color='#2a3a66', cloud_flow=1.0)),
       vfx='WOLFS')

# (v34, round 7 on Steel Kaleido: "Kaleido effects with other artists presets")
preset('DK_KALEIDOHEX', 'Hex Kaleido', 'Ducky 3D', 'MOD_MIRROR',
       'wo1fs\' mirror sections on his hex tunnel: the honeycomb tubes and their golden rims folded into eight wedges '
       'about the vanishing point, snapping round on the snare, every hit a ring of lit rims racing into the depth, '
       'on a tube filmed by a camera',
       look='HEX_TUNNEL', env='VOID', palette='EMBER',
       rig=('DK_TUNNEL', {'lens_W': 60.0, 'lens_color': '#2f6bff', 'ahead_W': 1500.0, 'ahead_at': 7.0,
                          'ahead_color': '#2f6bff', 'far_W': 6000.0, 'far_color': '#2f6bff', 'far_at': 30.0,
                          'haze': 0.02, 'haze_color': '#c9d6ff', 'haze_center': (0.0, 40.0, 0.4),
                          'haze_size': (16.0, 100.0, 16.0), 'look': 'AgX - Very High Contrast'}),
       vfx='KALEIDO_TUBE')
# ------------------------------------------------------------------------------------ Eduard_ov
preset('ED_RAZOR', 'Razor Tunnel', 'Eduard_ov', 'MESH_CIRCLE',
       'His razor-blade tunnel in his mono grade: nested hexagons, diamonds and triangles zooming endlessly on the '
       'beat and rolling, the shape changing every 4 bars, the light punching on the kick, the drops lifted',
       look='RAZOR', env='VOID', palette='STEEL', rig=('ED_PUNCHY', {'style': 'mono'}), flash=0.35,
       post={'exposure': -0.2})
preset('ED_LASER', 'Laser Corridor', 'Eduard_ov', 'LIGHT_SPOT',
       'A dark triangular corridor lit tile by tile, a laser zig-zagging wall to wall and lunging forward on every '
       'kick, his razor tunnel opening at the far end, all of it in one red',
       look='RAZOR', env='LASER', palette='BLOOD', layer_palette='BLOOD', rig=('ED_PUNCHY', {'style': 'laser'}),
       env_knobs={'tile_rest': 0.2, 'tile_power': 4000.0, 'haze': 0.008})

# ------------------------------------------------------------------------------------ Iago Mota
preset('IM_CORONA', 'Shock Corona', 'Iago Mota', 'LIGHT_SUN',
       'Hair-fine wisps thrown off a ring of light, each carrying the band and the hit of its birth: every kick '
       'fires a shell outward, over his dark blue-violet glow',
       look='CORONA', env='VOID', palette='STEEL', rig=('IM_GLOW', {'side': ((0.004, 0.010, 0.03), -1)}))
preset('IM_VORTEX', 'Vortex Ring', 'Iago Mota', 'MESH_TORUS',
       'His smoke ring: a rolling torus of hair-fine filaments in ember, rolling faster on the kick and widening, a '
       'band per sector, the youngest strands dim and the oldest fading cool',
       look='VORTEX_RING', env='VOID', palette='EMBER', rig='IM_GLOW')
# (v33: "more like this where it takes the effect and binds it to the music" - his plasma between two poles, and the
# corona and the vortex ring driven other ways)
preset('IM_PLASMA', 'Plasma Bridge', 'Iago Mota', 'FORCE_CHARGE',
       'His plasma seen from under one end: hair-fine filaments arcing up out of a glowing pole and away over your '
       'head, the far pole out of sight - each filament its band, flung out of the bundle as it gets loud and dark '
       'when it is quiet, the whole bundle bursting open on every kick and thrown sideways on the snare, the writhe '
       'snapping to a new shape on every beat, every hit a bolt of light running in along them from the poles, the '
       'bass bowing the arc higher',
       look='PLASMA_BRIDGE', env='VOID', palette='STEEL', rig='IM_GLOW',
       layers={'Span': 8.0, 'Arc': 1.6, 'Bass Arc': 1.6, 'Kick Spread': 1.4, 'Beat Jump': 1.0, 'Snare Kick': 0.3,
               'Band Reach': 1.2, 'Rest': 0.05, 'Band Glow': 0.9, 'Curve': 3.0, 'Hit Glow': 2.2, 'Kick Writhe': 1.0,
               'Run (s)': 0.18, 'Thickness': 0.003},
       mat={'*': {'MX Glow': 1.1}},
       place={'Plasma Bridge': {'loc': (2.6, 0.0, -0.8), 'rot': (0.0, 0.0, -0.95)}},
       cam={'mode': 1, 'radius': 6.0, 'height': 0.0, 'target_z': 0.7, 'lens': 22.0})
preset('IM_CORONABURST', 'Corona Burst', 'Iago Mota', 'LIGHT_SUN',
       'His corona thrown hard: every kick fires a shell of wisps three times as far, the loud bands twice as fast, '
       'curling as they fly, in ice blue and white',
       look='CORONA', env='VOID', palette='STEEL',
       layers={'Kick Push': 1.0, 'Band Speed': 5.0, 'Speed': 1.0, 'Swirl': 0.45, 'Life (s)': 1.1, 'Drag': 2.2},
       mat={'*': {'MX Accent': '#6fb8ff', 'MX Hot': '#f4fbff'}},
       rig=('IM_GLOW', {'side': ((0.004, 0.010, 0.03), -1)}))
preset('IM_CORONAEMBER', 'Ember Corona', 'Iago Mota', 'LIGHT_SUN',
       'His corona in embers: orange wisps thrown off a ring of fire, curling wide and drifting out of its plane, '
       'every kick a shell of sparks',
       look='CORONA', env='VOID', palette='EMBER',
       layers={'Swirl': 0.7, 'Spread': 0.35, 'Kick Push': 0.5, 'Band Speed': 3.2},
       mat={'*': {'MX Accent': '#ff6a1c', 'MX Hot': '#fff0d8'}},
       rig=('IM_GLOW', {'centre': (0.03, 0.008, 0.004), 'side': ((0.02, 0.004, 0.002), 1)}))
preset('IM_VORTEXICE', 'Ice Vortex', 'Iago Mota', 'MESH_TORUS',
       'His smoke ring in ice: blue-white filaments rolling over the torus twice as hard on the bass, widening on '
       'every kick, the oldest fading violet',
       look='VORTEX_RING', env='VOID', palette='STEEL',
       layers={'Bass Roll': 1.2, 'Kick Roll': 0.12, 'Kick Widen': 0.18, 'Band Swell': 0.7},
       mat={'*': {'MX Accent': '#6fb8ff', 'MX Hot': '#f4fbff', 'MX Fade': '#2c1d78'}},
       rig=('IM_GLOW', {'side': ((0.004, 0.010, 0.03), -1)}))
# (v33 wave 2: his energy blaster, three ways - round 6 on Corona and Vortex Ring: "more like this where it takes the
# effect and binds it to the music": every kick fires the bolt, the bands light the wisps)
preset('IM_BLASTERGOLD', 'Gold Beam', 'Iago Mota', 'LIGHT_SPOT',
       'His energy blaster in gold: every kick fires a white-hot bolt down the beam that cools to gold and burns out '
       'red as it flies, fiery wisps tearing off it into curls, shockwave rings racing out round the muzzle on every '
       'hit, each wisp its band',
       look='ENERGY_BLASTER', env='VOID', palette='EMBER', rig='IM_GLOW')
preset('IM_BLASTERBLUE', 'Blue Wisps', 'Iago Mota', 'LIGHT_SPOT',
       'His blue laser: the bolts ice blue and white, cyan wisps tearing off them into long turbulent strands that '
       'curl as they fly, more rings round the muzzle',
       look='ENERGY_BLASTER', env='VOID', palette='STEEL',
       layers={'Wisps': 110, 'Tear': 1.6, 'Tear Time (s)': 0.25, 'Curl Speed': 0.9, 'Curl Scale': 1.3,
               'Wisp Glow': 0.9, 'Rings': 9},
       mat={'*': {'MX Accent': '#2f8bff', 'MX Hot': '#eaf6ff', 'MX Fade': '#0a1a5a', 'MX Speck': '#7fe8ff'}},
       rig='IM_GLOW')
# (v34, round 7 on Corona Burst: "some tunnel variations ... more of a crt look ... the dull muted blue color tones
# instead on the variants"; on Ember Corona: "a variant with cloud + fogs (heavy)"; on Gold Beam: the green HUD; on
# Steel Kaleido: "Kaleido effects with other artists presets")
CORONA_BLUE = {'MX Accent': '#5f7fa3', 'MX Hot': '#c9d6e4'}
CORONA_GLOW = ('IM_GLOW', {'centre': (0.006, 0.008, 0.014), 'side': ((0.004, 0.006, 0.012), -1)})
preset('IM_CORONATUNNEL', 'Corona Tunnel', 'Iago Mota', 'LIGHT_SUN',
       'His corona as a tunnel on a dull blue tube: rings of light down a tunnel flown toward you, each throwing '
       'hair-fine wisps in to the middle and out to the walls, every hit a shell of wisps racing away into the depth, '
       'each wisp its band - slate blue, heavy scan lines and a grille, soft focus',
       look='CORONA_TUNNEL', env='VOID', palette='STEEL', mat={'*': CORONA_BLUE}, rig=CORONA_GLOW, vfx='CRT_BLUE')
preset('IM_CORONAWARP', 'Corona Warp', 'Iago Mota', 'LIGHT_SUN',
       'The corona tunnel at warp on a dull blue tube: the rings rushing at you with a surge on every beat, their '
       'wisps streaming past like stars, the hits throwing them wide - slate blue, heavy scan lines and a grille',
       look='CORONA_TUNNEL', env='VOID', palette='STEEL',
       layers={'Rings': 36, 'Spacing': 1.1, 'Speed (rings per beat)': 2.0, 'Ease': 2.5, 'Stream': 7.0,
               'Inward': 0.3, 'Wisp Speed': 0.8, 'Kick Push': 1.0, 'Trail (s)': 0.1},
       mat={'*': CORONA_BLUE}, rig=CORONA_GLOW, vfx='CRT_BLUE')
preset('IM_CORONASPIRAL', 'Corona Spiral', 'Iago Mota', 'LIGHT_SUN',
       'The corona tunnel wound into a spiral on a dull blue tube: each ring turned from the last, its wisps curling '
       'hard round the tunnel and in to the middle, every hit a spiral shell racing away - slate blue, scan lines',
       look='CORONA_TUNNEL', env='VOID', palette='STEEL',
       layers={'Twist': 0.3, 'Swirl': 1.6, 'Inward': 0.7, 'Ring Line': 0.6, 'Band Speed': 2.8},
       mat={'*': CORONA_BLUE}, rig=CORONA_GLOW, vfx='CRT_BLUE')
preset('IM_BLASTERHUD', 'Blaster HUD', 'Iago Mota', 'LIGHT_SPOT',
       'His energy blaster on an old green HUD display: every kick fires a bolt down the beam, wisps tearing off it '
       'into curls, shockwave rings round the muzzle - in a few levels of green phosphor on a curved tube, the '
       'outlines glowing on the kick, every line showing',
       look='ENERGY_BLASTER', env='VOID', palette='EMBER', mat={'*': {'MX Accent': '#b8ffc6', 'MX Hot': '#ffffff'}},
       rig=('IM_GLOW', {'centre': (0.0, 0.0, 0.0), 'side': ((0.0, 0.0, 0.0), 1)}), vfx='HUD_GREEN')
preset('IM_KALEIDO', 'Corona Kaleido', 'Iago Mota', 'MOD_MIRROR',
       'wo1fs\' mirror sections on his corona: the shell of ice-blue wisps thrown off the ring on every kick folded '
       'into six wedges turning slowly, split into its colours on the snare',
       look='CORONA', env='VOID', palette='STEEL',
       layers={'Kick Push': 1.0, 'Band Speed': 5.0, 'Speed': 1.0, 'Swirl': 0.45, 'Life (s)': 1.1, 'Drag': 2.2},
       mat={'*': {'MX Accent': '#6fb8ff', 'MX Hot': '#f4fbff'}},
       rig=('IM_GLOW', {'side': ((0.004, 0.010, 0.03), -1)}), vfx='KALEIDO_SIX')
# ------------------------------------------------------------------------------------ TheMathewFlames
preset('MF_MANGA', 'Warp Manga', 'TheMathewFlames', 'LIGHT_SUN',
       'His anime warp tunnel in flat bands and ink, rushing on the beat and re-drawn on 2s, manga focus lines '
       'stabbing in on the kick and a 1-bit impact frame on the drop',
       look='WARP_TUNNEL', env='VOID', palette='STEEL', rig='MF_TOON', vfx='MANGA')
preset('MF_PRINT', 'Speed Print', 'TheMathewFlames', 'TEXTURE',
       'His three layers of speed lines, a row a band, printed in ink halftone and ordered dither like a comic panel '
       'that moves with the song',
       look='SPEED_LINES', env='VOID', palette='TOXIC', vfx='PRINT', rig='MF_TOON')
# (v33: more of his: his impact frame as a visualizer - the star punched out on the kick, the toon rings - and his
# warp tunnel hit harder)
preset('MF_IMPACT', 'Impact Burst', 'TheMathewFlames', 'LIGHT_SUN',
       'His impact burst: a jagged anime star in flat hot-pink toon bands with an ink outline and a white core, '
       'punched out on every kick and snapping round on the beat, toon shockwave rings racing out on every hit, held '
       'on 2s, manga focus lines stabbing in on the kick',
       look='IMPACT_BURST', env='VOID', palette='STEEL', rig='MF_TOON', vfx='MANGA')
preset('MF_IMPACTCYAN', 'Impact Cyan', 'TheMathewFlames', 'LIGHT_SUN',
       'His impact burst in cyan on ink: a spikier star punched out harder on every kick, more rings racing out '
       'faster, a black-and-white impact frame on the biggest hits',
       look='IMPACT_BURST', env='VOID', palette='STEEL',
       layers={'Spikes': 22, 'Punch': 1.2, 'Spike Jitter': 0.6, 'Rings': 14, 'Ring Delay': 0.035},
       mat={'*': {'MX Accent': '#2fe0ff', 'MX Hot': '#ffffff'}}, rig='MF_TOON', vfx='IMPACT')
preset('MF_WARPIMPACT', 'Warp Impact', 'TheMathewFlames', 'VIEW_PERSPECTIVE',
       'His anime warp tunnel hit harder: the dashes rushing at you in flat bands and ink, a zoom blur and a flash on '
       'every kick, a shake on the snare',
       look='WARP_TUNNEL', env='VOID', palette='STEEL', layers={'Kick Pulse': 0.16, 'Speed (dashes per beat)': 1.5},
       rig='MF_TOON', vfx='IMPACT')
# (v33 wave 2: his red room and broadcast grades on his impact burst and warp tunnel)
preset('MF_REDROOM', 'Red Room', 'TheMathewFlames', 'LIGHT_SUN',
       'His red room: the impact burst in a duotone of near black and blood red with grain, punched out on every '
       'kick, its toon rings racing out, an impact frame on the downbeats of the drop',
       look='IMPACT_BURST', env='VOID', palette='STEEL', mat={'*': {'MX Accent': '#ff3a3a', 'MX Hot': '#ffd8cc'}},
       rig='MF_TOON', vfx='MF_REDROOM')
# (v34, round 7 on Impact Burst: "merge this with other high tech 3d presets to sort of have a clash contrast
# effect": his flat toon star punched out over a lit 3D tunnel - the clash of the two)
CLASH_LIGHTS = ({'name': 'Lens', 'color': '#bcd2ff', 'W': 180.0, 'at': (0.0, 0.25, -0.6), 'ch': 'kick', 'rest': 0.8,
                 'react': 0.4, 'radius': 0.3, 'fog': 0.2, 'shadow': False},
                {'name': 'Ahead', 'color': '#2a62ff', 'W': 2500.0, 'at': (0.0, 0.0, -3.0), 'ch': 'bass', 'rest': 0.7,
                 'react': 0.5, 'radius': 0.4, 'fog': 0.3})
preset('MF_CLASHLATTICE', 'Impact Lattice', 'TheMathewFlames', 'LIGHT_SUN',
       'His flat anime impact star punched out on every kick inside Ducky\'s lattice twist (round 8 on Impact '
       'Greeble: "change it from the blue blocks to another preset"): the hot-pink toon star and its ink rings, held '
       'on 2s, against the tunnel of bony webs and ice-blue wire wrung round you one way on a beat and back on the '
       'next in a cold fog - the two worlds clashing, manga focus lines stabbing in on the kick',
       look='LATTICE_TUNNEL', plus=['IMPACT_BURST'], env='VOID', palette='STEEL',
       layers={'Lattice Tunnel': {'Rest Glow': 0.03, 'Beat Twist': 9.0, 'Kick Twist': 5.0, 'Twist Ease': 3.0},
               'Impact Burst': {'Size': 2.2, 'Punch': 1.0, 'Rings': 12, 'Ring Spacing': 0.8}},
       mat={'Lattice Tunnel': {'MX Accent': '#2f6bff', 'MX Hot': '#e2eeff'}},
       place={'Impact Burst': {'loc': (0.0, 7.0, 0.4)}},
       rig=('MF_TOON', {'lights': CLASH_LIGHTS, 'haze': 0.03, 'haze_color': '#b9cbff', 'haze_center': (0.0, 40.0, 0.4),
                        'haze_size': (20.0, 90.0, 20.0)}), vfx='MANGA')
preset('MF_CLASHHEX', 'Impact Hex', 'TheMathewFlames', 'LIGHT_SUN',
       'His impact star in cyan on ink punched out over Ducky\'s hex tunnel: the flat toon star and its rings held '
       'on 2s against the glossy honeycomb tubes and their golden rims racing into the depth - a black-and-white '
       'impact frame on the biggest hits',
       look='HEX_TUNNEL', plus=['IMPACT_BURST'], env='VOID', palette='EMBER',
       layers={'Impact Burst': {'Size': 2.2, 'Spikes': 22, 'Punch': 1.2, 'Spike Jitter': 0.6, 'Rings': 14,
                                'Ring Delay': 0.035}},
       mat={'Impact Burst': {'MX Accent': '#2fe0ff', 'MX Hot': '#ffffff'}},
       place={'Impact Burst': {'loc': (0.0, 7.0, 0.4)}},
       rig=('MF_TOON', {'lights': ({'name': 'Lens', 'color': '#2f6bff', 'W': 120.0, 'at': (0.0, 0.25, -0.6),
                                    'ch': 'kick', 'rest': 0.8, 'react': 0.4, 'radius': 0.3, 'fog': 0.2,
                                    'shadow': False},
                                   {'name': 'Far', 'color': '#2f6bff', 'W': 6000.0, 'at': (0.0, 0.0, -30.0),
                                    'ch': 'bass', 'rest': 0.6, 'react': 0.6, 'radius': 0.6, 'fog': 0.4}),
                        'haze': 0.02, 'haze_center': (0.0, 40.0, 0.4), 'haze_size': (16.0, 100.0, 16.0)}),
       vfx='IMPACT')
preset('MF_CLASHHUD', 'Impact HUD', 'TheMathewFlames', 'LIGHT_SUN',
       'His impact star punched out inside Ducky\'s hologram cylinder: the flat pink toon star and its ink rings held '
       'on 2s, flown round the corners on the beat down a see-through tube drawn as his HUD, the hits racing down '
       'it as light - flat anime against the glowing grid',
       look='HUD_CYLINDER', plus=['IMPACT_BURST'], env='VOID', palette='STEEL',
       layers={'Impact Burst': {'Size': 1.6, 'Punch': 1.0}},
       place={'Impact Burst': {'loc': (0.0, 6.0, 0.4)}},
       rig=('MF_TOON', {'bloom': 0.55, 'threshold': 0.7}), vfx='MANGA')
# ------------------------------------------------------------------------------------ Max Hay
preset('MH_MONITORS', 'Kaleidoscope Cube', 'Max Hay', 'MESH_CUBE',
       'His kaleidoscope cube alone, turning in one warm beam from the side through the fog: its faces a mandala of '
       'the waveform folded eight ways, cut deeper on the kick and swirled by the bass, dust in the beam',
       look='KALEIDO_CUBE', env='VOID', palette='MOON', rig=('MH_KEY', {'haze': 0.02}),
       mat={'*': {'MX Glow': 1.7}})
preset('MH_TEMPLE', 'Temple Floor', 'Max Hay', 'OUTLINER_OB_LIGHTPROBE',
       'The floor of his temple hall alone: sunken stone wells in fog, each lit from below by its band so the light '
       'shoots up through the outlined cells and the spectrum ripples outward across them',
       look='RING_WELLS', env='VOID', palette='EMBER', rig=('MH_KEY', {'haze': 0.015}),
       layers={'Size X': 9.2, 'Size Y': 30.0, 'Tiles X': 11, 'Tiles Y': 34, 'Ring Radius': 0.0},
       place={'*': {'loc': (0.0, 1.5, -1.347)}})
preset('MH_DATA', 'Data Corridor', 'Max Hay', 'MOD_ARRAY',
       'An endless corridor of LED-rain screens sliding past on the bars, a cold ring at the end flaring on the kick '
       'and his kaleidoscope cube hanging in it',
       look='KALEIDO_CUBE', env='DATACORRIDOR', palette='STEEL', rig=('MH_KEY', {'key': False}))

# ------------------------------------------------------------------------------------ MTR Animation
preset('MTR_RINGS', 'Music Rings', 'MTR Animation', 'PROP_CON',
       'Rings of glowing beads carrying the song outward, a band a bead, on a glossy floor under a shaft of light '
       'through dusty haze, bursting into shards on the drop',
       look='BEAD_RINGS', env='VOID', palette='TOXIC', rig='MTR_SHAFT',
       layers={'Rings': 36, 'Beads': 160, 'Spacing': 0.13, 'Bead Size': 0.05},
       fx=[('*', 'SHATTER', {})])
preset('MTR_BLOOM', 'Spectrum Bloom', 'MTR Animation', 'OUTLINER_OB_FORCE_FIELD',
       'His flower: sixty scarlet petals bent by rotation, a bud in the quiet parts opening with the song, a ring of '
       'petals a band, under one shaft of light on a dark glossy floor',
       look='SPECTRUM_BLOOM', env='VOID', palette='BLOOD', dof=True, fstop=2.8,
       rig=('MTR_SHAFT', {'shaft_W': 3000.0, 'shaft_color': '#fff1e0', 'haze': 0.02}))
# (v33: more of his tutorials - his lightning bolt tree, struck on the beat)
# (v36, round 9 on Lightning Tree: "i swear there was a cloud preset we had from one of the skills that was like a
# realistic thick storm cloud ... can we test that one out"; on Lightning Clouds: "use the clouds i referenced ... and
# blend the lightning more into the clouds": Neb Motion's storm cloud bank (his cloud_storm / cloud_lightning_flight,
# EEVEE) - the bolts coming out of its base, a light at every fresh bolt lighting the cloud round it from within)
STORM_VOL = {'vol_tile': '4', 'vol_samples': 96, 'vol_end': 160.0, 'vol_dist': 0.85}
STORM_TREE = {'center': (0.0, 34.0, 15.5), 'size': (120.0, 120.0, 22.0), 'bands': ((-9.5, -5.5, 4.0, 10.0, 1.0),),
              'coverage': 0.62, 'density': 1.4, 'flow': 0.12, 'boil': 0.04, 'warp': 2.5, 'color': '#7c8496',
              'anisotropy': 0.45}
preset('MTR_LIGHTNING', 'Lightning in the Clouds', 'MTR Animation', 'LIGHT_SUN',
       'His lightning inside a thick storm cloud (Neb Motion\'s storm bank) with the bolts left out (round 10: "can '
       'we just have light in the clouds no bolts or particles"): every kick and snare lights the cloud from within '
       'where a bolt would strike - somewhere new each time, its return strokes flickering three times in a tenth of '
       'a second, then dark - the sheet lightning flaring deeper in the bank, a cold moon silvering the cloud between '
       'the strikes over a dark glossy floor',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       layers={'Strike On Hits': 1.0, 'Flash (s)': 0.22, 'Hit Glow': 2.0, 'Rest': 0.5, 'Return Flash': 3.0,
               'Height': 10.5, 'Light At': 0.1, 'Trees': 6, 'Tree Spacing': 3.6, 'Drift': 3.0},
       cam={'radius': 13.0, 'height': 0.6, 'target_z': 4.0, 'lens': 24.0},
       rig=('MTR_SHAFT', {'shaft': False, 'haze': 0.0, 'rim_W': 150.0, 'storm': STORM_TREE, 'moon_W': 1.2,
                          'moon_el': 38.0, 'moon_az': 160.0, 'strike_light': ('#dfe8ff', 18000.0, 2.5),
                          'vol': STORM_VOL, 'exposure': -0.2, 'dust': False,
                          'flashes': (('#dfe8ff', 40000.0, (-7.0, 22.0, 13.0), 'kick'),
                                      ('#dfe8ff', 30000.0, (9.0, 32.0, 14.0), 'snare')),
                          'flash_radius': 3.0}))
# (v35, round 8 on Lightning Tree: "can we also maybe try adding them into clouds that we are flying through and they
# more or less show up on the sides?"; v36: in Neb Motion's storm bank, round 9)
STORM_FLIGHT = {'center': (0.0, 70.0, 2.0), 'size': (90.0, 170.0, 36.0), 'bands': ((-16.0, -7.0, 7.0, 16.0, 1.0),),
                'coverage': 0.42, 'density': 1.3, 'flow': 2.5, 'boil': 0.05, 'warp': 4.0, 'color': '#80899f',
                'anisotropy': 0.4, 'clear': (2.5, 9.0, 0.0, -0.6)}
preset('MTR_STORMCLOUDS', 'Lightning Clouds', 'MTR Animation', 'LIGHT_SUN',
       'His bolts in a storm you fly through - Neb Motion\'s thick storm cloud (round 9): dark masses streaming past '
       'toward you, every kick and snare a new bolt out to one side somewhere ahead, leaning over as it runs through '
       'the cloud, half hidden in it - the leader down in a frame, the return strokes flickering - the cloud round it '
       'lit from within on the hit, the sheet lightning flaring in the banks, then dark again; the channel lit by the '
       'lows and the twigs by the highs',
       look='LIGHTNING_TREE', env='VOID', palette='STEEL',
       layers={'Strike On Hits': 1.0, 'Flash (s)': 0.22, 'Scatter': 1.0, 'Scatter Width': 16.0,
               'Scatter Depth': 50.0, 'Scatter Height': 3.0, 'Lean': 0.7, 'Height': 10.0, 'Trees': 4,
               'Thickness': 0.05, 'Hit Glow': 2.4, 'Rest': 0.6, 'Return Flash': 3.0, 'Branches': 9, 'Twigs': 16,
               'Light At': 0.3},
       cam={'mode': 3, 'radius': 10.0, 'height': 0.0, 'target_z': 1.4, 'lens': 20.0, 'drift': 0.5},
       rig=('MTR_SHAFT', {'shaft': False, 'ground': False, 'dust': False, 'rim_W': 0.0, 'haze': 0.0,
                          'storm': STORM_FLIGHT, 'moon_W': 1.0, 'moon_el': 35.0, 'moon_az': 160.0,
                          'strike_light': ('#d8e4ff', 40000.0, 1.5), 'vol': STORM_VOL, 'exposure': -0.2,
                          'flashes': (('#d8e4ff', 25000.0, (-14.0, 18.0, 4.0), 'kick'),
                                      ('#d8e4ff', 25000.0, (14.0, 26.0, 5.0), 'snare'),
                                      ('#d8e4ff', 18000.0, (0.0, 40.0, 10.0), 'kick')),
                          'flash_radius': 4.0}))
# (v37, round 10 on Lightning Clouds: "can we do a variant that just has light flashes instead of the bolts. can we
# also do a batch of 6 different cloud variations (day+night time not all thunder/lightning)" - the same flight through
# Neb Motion's cloud bank, at six hours of the day, most of them without a storm: the sun on the kick, the cloud
# swelling with the bass, a soft glow inside it on the hits)
FLIGHT_CAM = {'mode': 3, 'radius': 10.0, 'height': 0.0, 'target_z': 1.4, 'lens': 20.0, 'drift': 0.5}
FLIGHT_LIGHT = {'Strike On Hits': 1.0, 'Scatter': 1.0, 'Scatter Width': 16.0, 'Scatter Depth': 50.0,
                'Scatter Height': 3.0, 'Lean': 0.7, 'Height': 10.0, 'Trees': 4, 'Light At': 0.3}
SOFT_LIGHT = dict(FLIGHT_LIGHT, **{'Flicker': 0.0, 'Flash (s)': 0.7})
CLEAR_RIG = {'shaft': False, 'ground': False, 'dust': False, 'rim_W': 0.0, 'haze': 0.0, 'vol': STORM_VOL,
             'sun_ch': 'kick', 'sun_rest': 0.85, 'sun_react': 0.35}
preset('MTR_STORMFLASH', 'Flash Flight', 'MTR Animation', 'LIGHT_SUN',
       'Lightning Clouds with the bolts left out (round 10: "a variant that just has light flashes instead of the '
       'bolts"): flying through the storm, every kick and snare lights the cloud from within somewhere out to the '
       'side, flickering with the return strokes, the sheet lightning flaring in the banks, then dark again',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       layers=dict(FLIGHT_LIGHT, **{'Flash (s)': 0.22, 'Hit Glow': 2.4, 'Rest': 0.6, 'Return Flash': 3.0}),
       cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', {'shaft': False, 'ground': False, 'dust': False, 'rim_W': 0.0, 'haze': 0.0,
                          'storm': STORM_FLIGHT, 'moon_W': 1.0, 'moon_el': 35.0, 'moon_az': 160.0,
                          'strike_light': ('#d8e4ff', 60000.0, 3.0), 'vol': STORM_VOL, 'exposure': -0.2,
                          'flashes': (('#d8e4ff', 25000.0, (-14.0, 18.0, 4.0), 'kick'),
                                      ('#d8e4ff', 25000.0, (14.0, 26.0, 5.0), 'snare'),
                                      ('#d8e4ff', 18000.0, (0.0, 40.0, 10.0), 'kick')),
                          'flash_radius': 4.0}))
preset('MTR_CLOUDDAY', 'Day Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'The flight through the cloud bank on a bright day: white cumulus streaming past under a high sun and a deep '
       'blue sky, the sun flaring on the kick, the clouds thickening with the bass, a soft glow welling up inside '
       'them on the hits - no storm',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL', layers=SOFT_LIGHT, cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm=dict(STORM_FLIGHT, color='#f6f7fa', density=0.7, coverage=0.36,
                                                    anisotropy=0.5, flow=2.0),
                              sky_grad={'stops': [(-1.0, '#7d8ea8'), (0.0, '#d6e4f4'), (0.12, '#9cc3ee'),
                                                  (0.45, '#4f8fe0'), (1.0, '#1f5cc4')],
                                        'sun_color': '#fff8ec', 'sun_size': 0.9, 'sun_strength': 30.0, 'halo': 0.6,
                                        'ambient': 0.45},
                              sun_W=4.5, sun_color='#fff4e4', sun_el=55.0, sun_az=150.0, sun_angle=1.5,
                              strike_light=('#fff1dc', 8000.0, 5.0), exposure=-0.3, bloom=0.3)))
preset('MTR_CLOUDGOLD', 'Golden Hour Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'The flight at golden hour, straight into a low sun: the cloud masses dark against it with their edges '
       'burning gold, cream where it reaches them, the sky amber at the horizon and blue above; the sun flaring on '
       'the kick, a warm glow welling up inside the clouds on the hits',
       look='CLOUD_LIGHT', env='VOID', palette='EMBER', layers=SOFT_LIGHT, cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm=dict(STORM_FLIGHT, color='#ffe6cf', density=0.9, coverage=0.4,
                                                    anisotropy=0.72, flow=2.0),
                              sky_grad={'stops': [(-1.0, '#2a1d1c'), (-0.02, '#a8664a'), (0.0, '#ffb066'),
                                                  (0.06, '#f4c088'), (0.2, '#b9a9c4'), (0.5, '#6f86c4'),
                                                  (1.0, '#34509a')],
                                        'sun_color': '#ffd59c', 'sun_size': 1.0, 'sun_strength': 40.0, 'halo': 1.0,
                                        'ambient': 0.3},
                              sun_W=5.0, sun_color='#ffcf94', sun_el=5.0, sun_az=175.0, sun_angle=1.0,
                              strike_light=('#ffc88a', 8000.0, 5.0), exposure=-0.5, bloom=0.5)))
preset('MTR_CLOUDDAWN', 'Dawn Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'The flight at dawn: soft pink and lavender clouds, the sun just under the horizon off to the side lighting '
       'their tops rose, a pale violet sky; slow and quiet, a rose glow welling up inside them on the hits',
       look='CLOUD_LIGHT', env='VOID', palette='EMBER', layers=dict(SOFT_LIGHT, **{'Flash (s)': 0.9}), cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm=dict(STORM_FLIGHT, color='#efe1ee', density=0.8, coverage=0.4,
                                                    anisotropy=0.6, flow=1.4),
                              sky_grad={'stops': [(-1.0, '#2b2533'), (0.0, '#f2b7b5'), (0.08, '#d9b3cf'),
                                                  (0.3, '#9f9cd2'), (1.0, '#4d4f99')],
                                        'sun_color': '#ffc9b0', 'sun_size': 1.2, 'sun_strength': 12.0, 'halo': 1.2,
                                        'ambient': 0.4},
                              sun_W=2.5, sun_color='#ffb9a8', sun_el=3.0, sun_az=-120.0, sun_angle=2.0,
                              strike_light=('#ffb3c8', 7000.0, 5.0), exposure=-0.4, bloom=0.4)))
preset('MTR_CLOUDGREY', 'Overcast Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'The flight under a heavy grey sky: thick slate clouds, no sun, flat cold light, rain-heavy masses streaming '
       'past; now and then the snare lights one from deep inside, far off - sheet lightning, no bolts',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       layers=dict(FLIGHT_LIGHT, **{'Flash (s)': 0.3, 'Strike On Hits': 1.0, 'Snare Hits': 1.2}), cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm=dict(STORM_FLIGHT, color='#b8bec8', density=1.5, coverage=0.48,
                                                    anisotropy=0.3, flow=2.2),
                              sky_grad={'stops': [(-1.0, '#3c4048'), (0.0, '#8b9099'), (0.3, '#747a85'),
                                                  (1.0, '#5a606b')], 'sun_dir': None, 'ambient': 0.8},
                              sun_W=0.8, sun_color='#e6ebf2', sun_el=70.0, sun_az=120.0, sun_angle=20.0,
                              sun_ch=None, strike_light=('#e2e9ff', 30000.0, 4.0), exposure=-0.3, bloom=0.3)))
preset('MTR_CLOUDMOON', 'Moonlit Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'The flight at night under a full moon: dark blue cloud masses silvered along their tops, the moon\'s disc '
       'and halo in a navy sky, stars of light between the banks; quiet, a cold glow welling up inside the clouds on '
       'the kick',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL', layers=dict(SOFT_LIGHT, **{'Flash (s)': 0.8}), cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm=dict(STORM_FLIGHT, color='#aab4cc', density=1.1, coverage=0.42,
                                                    anisotropy=0.55, flow=1.6),
                              sky_grad={'stops': [(-1.0, '#03050b'), (0.0, '#121a30'), (0.2, '#0b1226'),
                                                  (1.0, '#040714')],
                                        'sun_color': '#e8eeff', 'sun_size': 1.1, 'sun_strength': 14.0, 'halo': 0.5,
                                        'ambient': 0.12},
                              sun_W=0.7, sun_color='#a9bcff', sun_el=28.0, sun_az=165.0, sun_angle=0.6,
                              sun_ch=None, strike_light=('#9fb6ff', 7000.0, 5.0), exposure=-0.7, bloom=0.5)))
preset('MTR_CLOUDSEA', 'Above the Clouds', 'MTR Animation', 'OUTLINER_DATA_VOLUME',
       'Flying low over the top of the cloud bank at sunset: a sea of cloud tops rolling past below, gold where the '
       'low sun ahead catches them, violet in their hollows, the sky burning orange at the horizon; the sun flaring on '
       'the kick, the tops heaving with the bass, a warm glow welling up under them on the hits',
       look='CLOUD_LIGHT', env='VOID', palette='EMBER',
       layers=dict(SOFT_LIGHT, **{'Scatter Height': -5.0}),
       cam=dict(FLIGHT_CAM, target_z=1.0, lens=22.0),
       rig=('MTR_SHAFT', dict(CLEAR_RIG, storm={'center': (0.0, 80.0, -13.0), 'size': (160.0, 200.0, 20.0),
                                                'bands': ((-9.0, -4.0, 2.0, 7.5, 1.0),), 'coverage': 0.55,
                                                'density': 1.0, 'flow': 2.0, 'boil': 0.04, 'warp': 3.0,
                                                'color': '#f3dccb', 'anisotropy': 0.7},
                              sky_grad={'stops': [(-1.0, '#3a2c3a'), (-0.02, '#c27b5c'), (0.0, '#ff9d58'),
                                                  (0.05, '#f6b07c'), (0.14, '#c9a2b8'), (0.4, '#7b86c6'),
                                                  (1.0, '#3a4f9c')],
                                        'sun_color': '#ffd29a', 'sun_size': 1.0, 'sun_strength': 40.0, 'halo': 1.1,
                                        'ambient': 0.3},
                              sun_W=5.0, sun_color='#ffc98a', sun_el=4.0, sun_az=180.0, sun_angle=1.0,
                              strike_light=('#ffc183', 8000.0, 6.0), exposure=-0.5, bloom=0.5)))
preset('MTR_BLOOMICE', 'Ice Bloom', 'MTR Animation', 'OUTLINER_OB_FORCE_FIELD',
       'His flower in ice: sixty pale blue petals opening with the song, a ring of petals a band, their tips flaring '
       'white on the kick, under his cold shaft of light',
       look='SPECTRUM_BLOOM', env='VOID', palette='STEEL', dof=True, fstop=2.8,
       layers={'Kick Flare': 0.6, 'Band Open': 0.5, 'Turn (turns per bar)': 0.03},
       mat={'*': {'MX Accent': '#6fb8ff', 'MX Hot': '#f4fbff'}},
       rig=('MTR_SHAFT', {'shaft_W': 6000.0, 'haze': 0.02}))
# (v33 wave 2: his fibre eye (the opening of "Geometry Nodes Are Getting INSANE") and the kit's ember eye)
preset('MTR_FIBREEYE', 'Fibre Eye', 'MTR Animation', 'HIDE_OFF',
       'His fibre eye: an eyeball whose iris is hundreds of glowing blue fibres from the pupil to the rim, each its '
       'band round the iris - the pupil opening on every kick, every hit a ring of light running out through the '
       'fibres - the eye looking round in jumps on the beat, under his cold shaft of light',
       look='FIBRE_EYE', env='VOID', palette='STEEL',
       rig=('MTR_SHAFT', {'shaft': True, 'cone': 30.0, 'haze': 0.012, 'rim_W': 180.0}))
preset('MTR_EMBEREYE', 'Ember Eye', 'MTR Animation', 'HIDE_OFF',
       'His ember eye: an orange fibre iris set in an eye of black rock whose gold veins flare on every kick, the '
       'pupil opening with the kick and the bass, rings of fire running out through the fibres',
       look='FIBRE_EYE', env='VOID', palette='EMBER',
       mat={'*': {'MX Accent': '#ff7a1a', 'MX Hot': '#ffe7b0', 'MX Sclera': '#141210', 'MX Vein Color': '#ffb02e',
                  'MX Vein Glow': 2.5, 'MX Wet': 0.25, 'MX Iris': '#0a0604'}},
       rig=('MTR_SHAFT', {'shaft': True, 'cone': 30.0, 'haze': 0.012, 'rim_W': 120.0}))
# (v34, round 7 on Steel Kaleido: "Kaleido effects with other artists presets")
preset('MTR_KALEIDO', 'Lightning Kaleido', 'MTR Animation', 'MOD_MIRROR',
       'wo1fs\' mirror sections on his lightning: the bolts struck anew on every beat folded into eight wedges about '
       'the middle, snapping round on the snare, flashing on the kick, on a tube filmed by a camera',
       look='LIGHTNING_TREE', env='VOID', palette='STEEL',
       layers={'Trees': 4, 'Tree Spacing': 2.6, 'Strikes per Beat': 2.0},
       mat={'*': {'MX Accent': '#b07aff', 'MX Hot': '#fbf4ff'}},
       rig=('MTR_SHAFT', {'shaft': False, 'haze': 0.012, 'rim_W': 150.0}), vfx='KALEIDO_TUBE')
# ------------------------------------------------------------------------------------ wo1fs
# (v33: "there was a groupchat we didnt quite finished but it was for a "wo1fs" style ... make a few presets from
# that": their look from their hand-off - dark, dull, dead: one cold tint (steel teal-grey, cyanide green) or only the
# reds, the picture on a tube filmed by a camera, glitches as punctuation on the hits - through their places and
# Mixxer's Looks, each in their light (Dead Signal) and one of their Visual FX chains)
WF_STORM = {'key_W': 0.0, 'rim_W': 0.0, 'haze': 0.14, 'haze_color': '#7a8296', 'haze_center': (0.0, 19.0, 0.4),
            'haze_size': (22.0, 46.0, 22.0), 'clouds': 1.0, 'cloud_scale': 0.045, 'cloud_cover': 0.55,
            'cloud_glow': 0.12, 'cloud_color': '#4a5675', 'cloud_flow': 10.0,
            'bolts': (('#dfe8ff', 11000.0, (-7.0, 4.0, -28.0), 'kick'), ('#eef2ff', 9000.0, (8.0, 2.5, -40.0), 'snare'),
                      ('#c6d4ff', 6000.0, (1.5, -3.0, -20.0), 'kick')), 'exposure': -0.2, 'bloom': 0.45}
preset('WF_FIELDCAGE', 'Field Cage', 'wo1fs', 'FORCE_MAGNETIC',
       'Their cage of field lines (Break Those Bones): the lines of a magnet\'s field bowing round a chrome core in '
       'five shells, each its band - every hit light running out along them from the core, the cage swelling on the '
       'kick - ropes waving across the frame with the bass, all in their steel tube: near mono under a cold '
       'teal-grey, scan lines, grille, grain, a flash on the kick',
       look='FIELD_CAGE', env='VOID', palette='STEEL',
       rig=('WF_SIGNAL', {'haze': 0.016, 'haze_center': (0.0, 4.0, 0.4), 'haze_size': (30.0, 30.0, 16.0)}),
       vfx='WOLFS')
preset('WF_STEELSTORM', 'Steel Storm', 'wo1fs', 'LIGHT',
       'Their storm in steel: the light-speed jump through dark banks of cloud lit from inside by lightning on the '
       'kick and the snare, jagged bolts among the streaks - all of it near mono under their cold teal-grey on a tube '
       'filmed by a camera, the frame flashing up on the kick',
       look='HYPERSPACE', env='VOID', palette='STEEL',
       layers={'Streaks': 420, 'Bolts': 0.2, 'Jag': 0.4, 'Points': 14, 'Bolt Flash': 6.0, 'White': 0.08,
               'Kick Flash': 0.6, 'Threshold': 0.72, 'Far Glow': 0.8},
       mat={'*': {'MX Accent': '#8fa6b0', 'MX Hot': '#f2f5f5', 'MX CRT': 0.6}},
       rig=('WF_SIGNAL', dict(WF_STORM, exposure=-0.8)), vfx='WOLFS')
preset('WF_CYANIDE', 'Cyanide Coil', 'wo1fs', 'MOD_SCREW',
       'Their Cyanide Christ: the lattice tunnel wringing round you on the beat in toxic green over a navy black, '
       'the jolts of the kick racing into the depth, on a tube filmed by a camera - scan lines, grille and grain, a '
       'soft glow, a flash on the kick',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL',
       layers={'Rest Glow': 0.04, 'Beat Twist': 18.0, 'Kick Twist': 8.0, 'Twist Ease': 4.0,
               'Speed (tiles per beat)': 0.125},
       mat={'*': {'MX Accent': '#7dff9a', 'MX Hot': '#eaffee'}},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 700.0, 'lens_color': '#bfffd0', 'far_W': 2000.0,
                          'far_color': '#3aff7a', 'far_at': 40.0, 'haze': 0.014, 'haze_color': '#b9ffcc',
                          'haze_center': (0.0, 40.0, 0.4), 'haze_size': (20.0, 90.0, 20.0), 'exposure': -0.7}),
       vfx='WOLFS_CYANIDE')
preset('WF_REDCUT', 'Red Cut', 'wo1fs', 'MOD_BUILD',
       'Their Garrucha cut in the dirt tunnel: flown round a corner on every bar down a lumpy burrow of grey earth, '
       'roots hanging from its roof, its floor bare (round 8: "remove the bone piles"), everything grey but the reds - '
       'the cracks in the earth '
       'bleeding red as the hits race down them - no lights but a dim torch, soft and grainy, the hole shaken and the '
       'frame strobing down to a third on the kick',
       look='BONE_TUNNEL', env='VOID', palette='EMBER',
       layers={'Corners': 1.0, 'Corner Every (beats)': 4.0, 'Wander': 0.4, 'Ease': 1.0, 'Speed (rings per beat)': 20.0,
               'Corner Radius': 6.5, 'Quake': 0.08, 'Bone Piles': 0.0},
       mat={'*': {'MX Accent': '#ff1a0a', 'MX Red': '#ff1a0a', 'MX Green': '#ff3a1a'}},
       sleeve_mat={'*': {'MX Fire': '#ff1a0a', 'MX Vein': 2.4}},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 300.0, 'lens_color': '#e8e4dc', 'far_W': 0.0,
                          'haze': 0.026, 'haze_color': '#a8a4a0', 'haze_center': (0.0, 20.0, 0.4),
                          'haze_size': (14.0, 50.0, 14.0)}),
       vfx='WOLFS_CUT')
preset('WF_DEADCHANNEL', 'Dead Channel', 'wo1fs', 'SEQ_PREVIEW',
       'Their dead channel: hologram walls of glitching panels flown through one after another, a new pattern on '
       'every beat, through a dying tube filmed - a third of the colour, sickly green-grey shadows and bone '
       'highlights, heavy grain, static slices bursting on the kick, the picture tearing on the snare',
       look='GLITCH_WALL', env='VOID', palette='SICK',
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'haze': 0.004, 'exposure': -0.4}), vfx='WOLFS_DEAD')
preset('WF_KALEIDO', 'Steel Kaleido', 'wo1fs', 'MOD_MIRROR',
       'Their Meshuggah mirror sections: the twisting isoline tunnel folded into eight wedges about its centre, '
       'snapping round on the snare, near mono under their cold teal-grey on a tube filmed by a camera',
       look='ISO_TUNNEL', env='VOID', palette='STEEL',
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'haze': 0.006, 'haze_center': (0.0, 45.0, 0.4),
                          'haze_size': (20.0, 100.0, 20.0), 'bloom': 0.5, 'threshold': 0.8, 'exposure': -0.8}),
       vfx='WOLFS_KALEIDO')
preset('WF_DOORHALL', 'Door Hall', 'wo1fs', 'MESH_PLANE',
       'Their hall of doorways from the Iowa visual: a grey plaster corridor cut by partitions, each a moulded '
       'doorway stepped three deep with plinths and a cornice, wainscot, side doors ajar onto the dark, papers on the '
       'checker tiles - flown down on the beat toward a dim empty doorway, a bulb in every bay carrying the music '
       'down the hall, light washing in from the left on the kick and the right on the snare - near mono under their '
       'cold teal-grey on a tube filmed by a camera, the frame flashing up on the kick',
       look='DOOR_HALL', env='VOID', palette='STEEL', layers={'Figure': 0.0},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'lens_color': '#e3e9e9',
                          'bolts': (('#e3e9e9', 380.0, (-1.3, 0.3, 0.5), 'kick', 0.6),
                                    ('#e3e9e9', 380.0, (1.3, 0.3, 0.5), 'snare', 0.6)),
                          'haze': 0.02, 'haze_color': '#dfe4e4', 'haze_center': (0.0, 18.0, 0.4),
                          'haze_size': (4.0, 44.0, 5.0), 'exposure': -0.3}),
       vfx='WOLFS')
# (v33 wave 2: more of their places - the glyph street and canyon (S8, S16), the wall of sets (S2) - and more of their
# themes: the found tape, the security camera, the visual mixes, the rust film, the blood signal)
preset('WF_GLYPHSTREET', 'Glyph Street', 'wo1fs', 'OUTLINER_OB_FONT',
       'Their glyph street: flown down between two walls of glyph columns crawling down, each column a band lit from '
       'the street up as high as it is loud, the top glyph white-hot - every hit a wave of light racing away down '
       'both walls - fins jutting out, wet pavers, fog, near mono under their cold teal-grey on a tube filmed by a '
       'camera',
       look='GLYPH_STREET', env='VOID', palette='STEEL',
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 160.0, 'far_W': 300.0, 'haze': 0.025,
                          'haze_color': '#dfe4e4', 'haze_center': (0.0, 40.0, 4.0), 'haze_size': (16.0, 100.0, 20.0)}),
       vfx='WOLFS')
preset('WF_GLYPHCANYON', 'Glyph Canyon', 'wo1fs', 'OUTLINER_OB_FONT',
       'Their glyph canyon in the Garrucha cut: a slot of glyph slabs fifty metres deep and five wide with slabs '
       'bridging it high up, flown through as the red glyphs climb with their bands, a shaft of light down from the '
       'slit of sky - grey but for the reds, the frame strobing down on the kick',
       look='GLYPH_STREET', env='VOID', palette='EMBER',
       layers={'Width': 5.0, 'Height': 48.0, 'Height Jitter': 0.25, 'Bridges': 6, 'Glyph Size': 0.6,
               'Column Width': 1.4, 'Depth Jitter': 1.0, 'Fins': 0.0},
       mat={'*': {'MX Accent': '#ff2a1a', 'MX Hot': '#ffe8e0'}},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'far_W': 0.0,
                          'lights': ({'name': 'Sky', 'color': '#e8e4dc', 'W': 4000.0, 'at': (0.0, 30.0, 44.0),
                                      'ch': 'bass', 'rest': 0.8, 'react': 0.4, 'radius': 3.0, 'fog': 1.0},),
                          'haze': 0.03, 'haze_color': '#a8a4a0', 'haze_center': (0.0, 40.0, 20.0),
                          'haze_size': (8.0, 100.0, 50.0)}),
       vfx='WOLFS_CUT')
preset('WF_TVWALL', 'TV Wall', 'wo1fs', 'WINDOW',
       'Their wall of sets: tube TVs stacked on metal shelves, each its band - its picture collapsing to a line and a '
       'dot as the band dies, opening again as it comes back - static bursting on a new few sets on every kick, '
       'scopes tracing the waveform, pictures rolling on the snare, all through their dead channel: a dying tube, '
       'filmed',
       look='TV_WALL', env='VOID', palette='STEEL',
       rig=('WF_SIGNAL', {'key_W': 420.0, 'rim_W': 160.0, 'haze': 0.012, 'haze_center': (0.0, -2.0, 0.4),
                          'haze_size': (14.0, 14.0, 8.0)}),
       cam={'mode': 0, 'orbit_range': 32.0, 'bars_per_orbit': 8.0, 'radius': 8.0, 'height': 1.9, 'target_z': 1.2,
            'drift': 0.5, 'punch': 0.05},
       vfx='WOLFS_DEAD')
preset('WF_SCOPEWALL', 'Scope Wall', 'wo1fs', 'WINDOW',
       'The wall of sets as their dead terminal, every set an audio inspector (round 8: "all the TVs playing some '
       'sort of audio inspector instead of the noise"): spectrum analysers with their peaks held, LED meters for the '
       'kick, the snare, the bass and the mix, spectrograms scrolling, goniometers tracing the stereo, scopes tracing '
       'the waveform - only a few sets in fine static - each set\'s power its band, collapsing to a line as it dies, '
       'mono green on a curved tube with every line showing',
       look='TV_WALL', env='VOID', palette='STEEL',
       layers={'Static': 0.08, 'Bars': 0.0, 'Blue': 0.0, 'Scope': 0.18, 'Spectrum': 0.26, 'Meters': 0.14,
               'Waterfall': 0.16, 'Phase': 0.14, 'Dead': 0.04, 'Columns': 6, 'Burst': 0.08, 'Collapse': 0.12,
               'Off': 0.03, 'Seed': 3},
       rig=('WF_SIGNAL', {'key_W': 420.0, 'rim_W': 160.0, 'haze': 0.012, 'haze_center': (0.0, -2.0, 0.4),
                          'haze_size': (14.0, 14.0, 8.0)}),
       cam={'mode': 0, 'orbit_range': 32.0, 'bars_per_orbit': 8.0, 'radius': 8.0, 'height': 1.9, 'target_z': 1.2,
            'drift': 0.5, 'punch': 0.05},
       vfx='WOLFS_TERMINAL')
preset('WF_FOUNDTAPE', 'Found Tape', 'wo1fs', 'MESH_PLANE',
       'Their hall of doorways on a found tape: flown down the moulded doorways toward the dark at the end, the side '
       'walls bare (round 8: "not have any doors on the side walls"), a bulb in every bay carrying the music down the '
       'hall, light washing in from the sides on the kick and the snare - as a camcorder tape played back: soft, the '
       'colour bleeding late, the tape wobbling with the bass, the tracking tearing through on the snare',
       look='DOOR_HALL', env='VOID', palette='STEEL', layers={'Figure': 0.0, 'Door Glow': 0.0, 'Side Doors': 0.0},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'lens_color': '#e3e9e9',
                          'bolts': (('#e3e9e9', 380.0, (-1.3, 0.3, 0.5), 'kick', 0.6),
                                    ('#e3e9e9', 380.0, (1.3, 0.3, 0.5), 'snare', 0.6)),
                          'haze': 0.02, 'haze_color': '#dfe4e4', 'haze_center': (0.0, 18.0, 0.4),
                          'haze_size': (4.0, 44.0, 5.0), 'exposure': -0.3}),
       vfx='WOLFS_TAPE')
# (v35, round 8 on Found Tape: "a variation that has the same door we are going into on all 4 corners; another
# variation that takes 90 degree turns"; v36, round 9 on Four Doors: "i meant like in one hallway, on each wall there
# is a door. its like a giant floor of hallway doors that we go through ... on the side ways there are doors that we
# turn into on the bpm beats"; on Tape Corners: "the speed on the corner changes be a bit smoother or faster")
preset('WF_FOURDOORS', 'Four Doors', 'wo1fs', 'MESH_PLANE',
       'The found tape\'s hall as a whole floor of it: every bay a door in each of its four walls - the moulded '
       'doorways ahead and behind, a shut door in either side wall - flown through bay after bay and turning left or '
       'right into the next hall on the bar (never three times the same way, so the hall ahead can\'t fold back '
       'through you), the bulbs carrying the music, light washing in on the kick and the snare - on the camcorder '
       'tape: soft, the colour bleeding late, the tracking tearing through on the snare',
       look='DOOR_HALL', env='VOID', palette='STEEL',
       layers={'Figure': 0.0, 'Door Glow': 0.0, 'Side Doors': 1.0, 'Both Walls': 1.0, 'Corners': 1.0, 'Maze': 1.0,
               'Doors Ajar': 0.0,
               'Even Turns': 1.0, 'Corner Every (beats)': 4.0, 'Corner Radius': 2.04, 'Speed (frames per beat)': 0.75},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'lens_color': '#e3e9e9',
                          'bolts': (('#e3e9e9', 380.0, (-1.3, 0.3, 0.5), 'kick', 0.6),
                                    ('#e3e9e9', 380.0, (1.3, 0.3, 0.5), 'snare', 0.6)),
                          'haze': 0.02, 'haze_color': '#dfe4e4', 'haze_center': (0.0, 18.0, 0.4),
                          'haze_size': (14.0, 44.0, 14.0), 'exposure': -0.3}),
       vfx='WOLFS_TAPE')
preset('WF_TAPECORNERS', 'Tape Corners', 'wo1fs', 'MESH_PLANE',
       'The found tape\'s hall turning a right angle on the beat every two bars: flown down the moulded doorways at '
       'one even speed and swung smoothly round the corner into the next stretch of the same hall (round 9: no surge '
       'round the corners, and a bit quicker), the walls bare, a bulb in every bay carrying the music, light washing '
       'in on the kick and the snare - on the camcorder tape, soft and late, the tracking tearing through on the '
       'snare',
       look='DOOR_HALL', env='VOID', palette='STEEL',
       layers={'Figure': 0.0, 'Door Glow': 0.0, 'Side Doors': 0.0, 'Corners': 1.0, 'Corner Every (beats)': 8.0,
               'Even Turns': 1.0, 'Corner Radius': 3.0, 'Speed (frames per beat)': 0.75},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'lens_color': '#e3e9e9',
                          'bolts': (('#e3e9e9', 380.0, (-1.3, 0.3, 0.5), 'kick', 0.6),
                                    ('#e3e9e9', 380.0, (1.3, 0.3, 0.5), 'snare', 0.6)),
                          'haze': 0.02, 'haze_color': '#dfe4e4', 'haze_center': (0.0, 18.0, 0.4),
                          'haze_size': (14.0, 44.0, 14.0), 'exposure': -0.3}),
       vfx='WOLFS_TAPE')
preset('WF_CCTV', 'Surveillance', 'wo1fs', 'MESH_PLANE',
       'The hall of doorways as their security camera sees it: grey and soft, heavy lines and grain, the moulded '
       'doorways and the side doors ajar flown past toward the dark at the end, light washing in from the left and '
       'right off screen for a moment on the hits, the picture dropping out on the hits and flickering down on the '
       'snare as the bulbs carry the light down the hall',
       look='DOOR_HALL', env='VOID', palette='STEEL', layers={'Figure': 0.0, 'Door Glow': 0.0},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 140.0, 'lens_color': '#e3e9e9',
                          'bolts': (('#e3e9e9', 380.0, (-1.3, 0.3, 0.5), 'kick', 0.6),
                                    ('#e3e9e9', 380.0, (1.3, 0.3, 0.5), 'snare', 0.6)),
                          'haze': 0.02, 'haze_color': '#dfe4e4', 'haze_center': (0.0, 18.0, 0.4),
                          'haze_size': (4.0, 44.0, 5.0), 'exposure': -0.3}),
       vfx='WOLFS_CCTV')
preset('WF_VISUALMIX', 'Visual Mix', 'wo1fs', 'MOD_BUILD',
       'Their visual mixes (Iowa, NAILS) on the shape-shifting greeble tube: its bricks snapping into a new shape on '
       'every beat, grey to the last pixel, torn and moshed on the drums, a negative flash on every downbeat, on a '
       'tube filmed by a camera',
       look='GREEBLE_TUBE', env='VOID', palette='STEEL',
       layers={'Shape Shift': 2.4, 'Shift Every (beats)': 1.0, 'Shift Ease': 4.0, 'Hit Shift': 0.8,
               'Shift Spread': 0.6, 'Wall Jitter': 0.6, 'Tilt Jitter': 32.0, 'Size Jitter': 0.6, 'Blocks': 190,
               'Width': 5.4, 'Spin (turns per bar)': 0.0, 'Kick Nudge': 0.0, 'Windows': 0.0, 'Hit Windows': 0.0,
               'Drop Windows': 0.0},
       mat={'*': {'MX Metal': '#4a4c50', 'MX Roughness': 0.4}},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 260.0, 'far_W': 500.0, 'haze': 0.02,
                          'haze_center': (0.0, 20.0, 0.4), 'haze_size': (8.0, 50.0, 8.0)}),
       vfx='WOLFS_MIX')
preset('WF_EYE', 'The Eye', 'wo1fs', 'HIDE_OFF',
       'Their eye in the dark on a decayed film print: a great eyeball looking round in jumps on the beat, its iris '
       'of pale fibres each its band, the pupil opening on the kick, rings of light running out through it - near '
       'mono in rust, the gate weaving, the light flickering on the hats, heavy grain',
       look='FIBRE_EYE', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#c8c0b0', 'MX Hot': '#ffffff', 'MX Sclera': '#6e6862', 'MX Vein Color': '#5a0c0c'}},
       rig=('WF_SIGNAL', {'key_W': 220.0, 'rim_W': 160.0, 'haze': 0.012}),
       vfx='WOLFS_RUST')
preset('WF_BLOODSORT', 'Blood Signal', 'wo1fs', 'SORTALPHA',
       'Bad Normals\' pixel sort in their blood signal: streaks melting off a dark stone as long as their bands are '
       'loud, the hits dripping down them, in black, blood red and white, the frame strobing down on the kick',
       look='PIXEL_SORT', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#ff2a1a', 'MX Hot': '#ffffff', 'MX Cool': '#5a0505'}},
       rig=('WF_SIGNAL', {'key_W': 260.0, 'rim_W': 120.0, 'haze': 0.01}),
       vfx='WOLFS_BLOOD')
# (v34, round 7 on The Eye: "some variants that are more real life eye looking"; on Glyph Street: "a variant that has
# the right degree turns on beat ... the floor a bit more hologramish"; on Visual Mix: "try this effect on other
# tunnel like presets"; and the old radar HUD)
EYE_REAL = {'MX Glow': 0.0}
preset('WF_EYEREAL', 'Real Eye', 'wo1fs', 'HIDE_OFF',
       'Their eye made real: a great wet eye in the dark looking round in jumps on the beat - a hazel iris of radial '
       'fibres with crypts and a dark limbal ring, the pupil opening on the kick and the bass, fine veins in the '
       'white - on a camcorder tape played back, the colour bleeding late',
       look='FIBRE_EYE', env='VOID', palette='STEEL', surface='EYE_REAL',
       layers={'Fibres': 1, 'Fibre Width': 0.0002, 'Kick Open': 0.3, 'Bass Open': 0.15, 'Look Around': 12.0},
       mat={'*': dict(EYE_REAL, **{'MX Iris': '#4f6a3a', 'MX Collarette': '#a8702a', 'MX Veins': 0.5,
                                   'MX Vein Glow': 0.0})},
       cam={'radius': 3.4, 'lens': 50.0},
       rig=('WF_SIGNAL', {'key_W': 260.0, 'rim_W': 140.0, 'haze': 0.008}), vfx='WOLFS_TAPE')
preset('WF_EYEBLUE', 'Blue Eye', 'wo1fs', 'HIDE_OFF',
       'A pale blue eye close up on a gritty tube: radial fibres in ice blue round an amber ring, the pupil opening '
       'wide on every kick and closing as it fades, the eye darting on the beat, the wet coat catching the light',
       look='FIBRE_EYE', env='VOID', palette='STEEL', surface='EYE_REAL',
       layers={'Fibres': 1, 'Fibre Width': 0.0002, 'Kick Open': 0.45, 'Bass Open': 0.1, 'Look Around': 16.0,
               'Jump Every (beats)': 1.0},
       mat={'*': dict(EYE_REAL, **{'MX Iris': '#5d86b4', 'MX Collarette': '#b08a4a', 'MX Veins': 0.35})},
       cam={'radius': 3.0, 'lens': 55.0},
       rig=('WF_SIGNAL', {'key_W': 300.0, 'rim_W': 120.0, 'haze': 0.006}), vfx='CRT_GRIT')
preset('WF_EYEBLOOD', 'Bloodshot', 'wo1fs', 'HIDE_OFF',
       'A brown eye going bloodshot in their red cut: everything grey but the reds - the veins in the white swelling '
       'red on every kick and fading - the pupil opening with the hits, the eye looking round in jumps, soft and '
       'grainy, the frame strobing down on the kick',
       look='FIBRE_EYE', env='VOID', palette='STEEL', surface='EYE_REAL',
       layers={'Fibres': 1, 'Fibre Width': 0.0002, 'Kick Open': 0.3, 'Bass Open': 0.12},
       mat={'*': dict(EYE_REAL, **{'MX Iris': '#5a3a22', 'MX Collarette': '#7a4a1c', 'MX Veins': 1.0,
                                   'MX Vein Color': '#c4141a', 'MX Vein Glow': 3.0, 'MX Vein Reach': 0.9})},
       cam={'radius': 7.0, 'lens': 50.0},                 # (round 8: "the blood shot part is a bit off screen")
       rig=('WF_SIGNAL', {'key_W': 260.0, 'rim_W': 140.0, 'haze': 0.008}), vfx='WOLFS_CUT')
# (v36, round 9 on Bloodshot: "shouldnt the veins still go up a bit further? can we also make a variant that doesnt
# have the veins glow": the veins reach on toward the iris (MX Vein Reach); Bloodshot Raw - the same eye, its veins
# dark blood red and never glowing)
preset('WF_EYEBLOODRAW', 'Bloodshot Raw', 'wo1fs', 'HIDE_OFF',
       'Bloodshot without the glow: a brown eye in their red cut, its veins real vessels (round 10: "is it possible '
       'to make these veins more realistic?") - a few thick trunks running in from the back toward the iris, '
       'wandering, splitting into thinner branches and fine capillaries, soft under the surface and dark at their '
       'cores, the white flushed pink round them - no light of their own; the pupil opening with the hits, the eye '
       'looking round in jumps, soft and grainy, the frame strobing down on the kick',
       look='FIBRE_EYE', env='VOID', palette='STEEL', surface='EYE_REAL',
       layers={'Fibres': 1, 'Fibre Width': 0.0002, 'Kick Open': 0.3, 'Bass Open': 0.12},
       mat={'*': dict(EYE_REAL, **{'MX Iris': '#5a3a22', 'MX Collarette': '#7a4a1c', 'MX Veins': 0.9,
                                   'MX Vein Color': '#c81c24', 'MX Vein Glow': 0.0, 'MX Vein Reach': 0.75,
                                   'MX Vein Style': 1.0})},
       cam={'radius': 7.0, 'lens': 50.0},
       rig=('WF_SIGNAL', {'key_W': 260.0, 'rim_W': 140.0, 'haze': 0.008}), vfx='WOLFS_CUT')
preset('WF_GLYPHCORNERS', 'Glyph Corners', 'wo1fs', 'OUTLINER_OB_FONT',
       'Their glyph street round the corners: flown down between the walls of crawling glyph columns, whipping round '
       'a sharp right angle on the beat every bar, each column a band lit as high as it is loud, every hit a wave '
       'racing away down the walls - and down the floor, a dark glass grid of hologram light - near mono under their '
       'cold teal-grey on a tube filmed by a camera',
       look='GLYPH_STREET', env='VOID', palette='STEEL',
       layers={'Width': 6.0, 'Length': 34.0, 'Speed (m per beat)': 4.0, 'Corners': 1.0, 'Corner Every (beats)': 4.0,
               'Turn Beats': 0.5, 'Corner Radius': 5.5, 'Fins': 0.0, 'Fade (m)': 40.0},
       mat={'*': {'MX Holo': 1.0, 'MX Holo Cell': 1.0}},
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 160.0, 'far_W': 0.0, 'haze': 0.025,
                          'haze_color': '#dfe4e4', 'haze_center': (0.0, 20.0, 4.0), 'haze_size': (30.0, 60.0, 20.0)}),
       vfx='WOLFS')
preset('WF_RADAR', 'Radar', 'wo1fs', 'MESH_CIRCLE',
       'Their dead terminal as an old radar HUD: range rings and bearing ticks, a sweep turning once a bar with its '
       'glow trailing behind, painting each bearing\'s band as blips that fade after it - more and bigger the louder '
       'it was - every kick a ping racing out from the middle, the spectrum traced round the rim, in green phosphor '
       'on a curved tube',
       look='RADAR_SCOPE', env='VOID', palette='STEEL',
       rig=('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'haze': 0.0}), vfx='HUD_GREEN')
MIX_RIG = ('WF_SIGNAL', {'key_W': 0.0, 'rim_W': 0.0, 'lens_W': 260.0, 'far_W': 500.0, 'haze': 0.02,
                         'haze_center': (0.0, 20.0, 0.4), 'haze_size': (8.0, 50.0, 8.0)})
preset('WF_MIXRINGS', 'Mix Rings', 'wo1fs', 'MESH_TORUS',
       'Their visual mixes on the ring tunnel: flown round a sharp corner on every bar down the hairline rings, each '
       'the spectrum of its moment, every hit a ring racing away - grey to the last pixel, torn and moshed on the '
       'drums, a negative flash on every downbeat, on a tube filmed by a camera',
       look='RING_TUNNEL', env='VOID', palette='STEEL',
       layers={'Corners': 1.0, 'Corner Radius': 6.5, 'Corner Every (beats)': 4.0, 'Turn Beats': 0.5,
               'Speed (rings per beat)': 36.0, 'Bass Sway': 0.0, 'Sleeve': 1.0, 'Fade (m)': 24.0},
       rig=MIX_RIG, vfx='WOLFS_MIX')
preset('WF_MIXHEX', 'Mix Hex', 'wo1fs', 'MESH_CYLINDER',
       'Their visual mixes on the hex tunnel: the honeycomb tubes racing into the depth, every hit a ring of lit rims '
       'down them - grey to the last pixel, torn and moshed on the drums, a negative flash on every downbeat',
       look='HEX_TUNNEL', env='VOID', palette='EMBER', rig=MIX_RIG, vfx='WOLFS_MIX')
preset('WF_MIXLATTICE', 'Mix Lattice', 'wo1fs', 'MOD_WIREFRAME',
       'Their visual mixes on the lattice tunnel: the bony webs wringing round you on the beat, every kick a jolt '
       'racing into the depth - grey to the last pixel, torn and moshed on the drums, a negative flash on every '
       'downbeat',
       look='LATTICE_TUNNEL', env='VOID', palette='STEEL', layers={'Beat Twist': 9.0, 'Kick Twist': 5.0},
       rig=MIX_RIG, vfx='WOLFS_MIX')
# ------------------------------------------------------------------------------------ XVNI
preset('XV_GRAVES', 'Grave Rows', 'XVNI', 'OUTLINER_OB_POINTCLOUD',
       'The night field of his grave rows with the stones taken away: wet ground gliding toward a teal glow under '
       'fog, an aurora rising over it band by band, a cold moon behind',
       look='AURORA', env='GRAVES', palette='SICK', hide=['MX_Env_Headstones'],
       rig=('XV_MOON', {'ground': False, 'practical': False, 'exposure': -1.0}))
preset('XV_BLOODMOON', 'Blood Moon', 'XVNI', 'LIGHT_HEMI',
       'His blood moon alone in the night: a huge ember moon breathing with the bass, a corona of flame tongues '
       'round its rim, a band a tongue, flaring on the kick, a cold white halo behind it in the haze',
       look='BLOOD_MOON', env='VOID', palette='BLOOD',
       rig=('XV_MOON', {'ground': False, 'practical': False, 'halo': True, 'haze': 0.004, 'center': (0.0, 0.0, 0.0),
                        'moon_az': 180.0, 'moon_el': 16.0, 'exposure': -0.6}))
preset('XV_SKYLINE', 'Paleblood Skyline', 'XVNI', 'LIGHT_SUN',
       'A gothic skyline of spires against a violet night seen over the top of a terrace railing, windows '
       'flickering on the hats, and a huge blood moon in the open sky between them with flame tongues licking round '
       'its rim, a band a tongue',
       look='BLOOD_MOON', env='PALEBLOOD', palette='BLOOD',
       rig=('XV_MOON', {'ground': False, 'center': (0.0, 0.0, 0.0), 'moon_az': 180.0, 'moon_el': 16.0,
                        'exposure': -0.4}))
# ==================================================================================== v35: the artists studied least
# (round 8: "continue studying new presets we havent adding yet from the artists not fully studied")
# ------------------------------------------------------------------------------------ CGMatter
preset('CGM_HOLOGLOBE', 'Hologram Globe', 'CGMatter', 'WORLD',
       'His hologram network globe: a boiling sphere of glowing nodes, each its band and pushed out as it gets loud, '
       'a share of the edges between them drawn and re-rolled on every beat, dashed HUD rings turning round it, a '
       'faint shell of latitude and longitude, every beat a scan sweeping up the globe as bright as the kick - over '
       'his dark studio floor',
       look='HOLO_GLOBE', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#22d3ff', 'MX Hot': '#e6fdff'}},
       rig=('CGM_STUDIO', {'floor': -1.1}))
preset('CGM_HOLOGLOBERED', 'Alert Globe', 'CGMatter', 'WORLD',
       'His hologram globe on red alert on a gritty tube: more of the network drawn and re-rolled twice a beat, five '
       'HUD rings spinning faster, the scans sweeping up it white-hot on the kick',
       look='HOLO_GLOBE', env='VOID', palette='BLOOD',
       layers={'Edge Share': 0.6, 'Re-roll Every (beats)': 0.5, 'Rings': 5, 'Ring Spin': 0.5, 'Scan Glow': 5.0,
               'Boil': 0.1, 'Band Push': 0.2},
       mat={'*': {'MX Accent': '#ff2a3a', 'MX Hot': '#ff9a8c', 'MX Glow': 1.8}},
       rig=('CGM_CRT', {'exposure': 0.0}), vfx='CRT_GRIT')
# ------------------------------------------------------------------------------------ Cinematic Cookie
CC_NEAR = ({'name': 'Near', 'color': '#dfe6ef', 'W': 150.0, 'at': (0.0, 2.5, 0.4), 'ch': 'kick', 'rest': 0.8,
            'react': 0.3, 'radius': 0.3, 'fog': 0.2},)      # (a dim light just ahead: the near hairs' sheen)
preset('CC_LIGHTTUNNEL', 'Light Tunnel', 'Cinematic Cookie', 'STRANDS',
       'His abstract light tunnel: a tube lined with tens of thousands of inward hairs twisted by turbulence, a '
       'random few with glowing blue tips, raced down through a 14 mm lens toward the white disc at its end; every '
       'hit races down it as a band of lit tips, the bass twisting the hairs - two tones and black',
       look='HAIR_TUNNEL', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#3f8cff', 'MX Hot': '#e8f4ff'}},
       rig=('CC_TWOTONE', {'end_W': 20000.0, 'end_at': 57.0, 'haze': 0.012, 'lights': CC_NEAR}))
preset('CC_AMBERTUNNEL', 'Amber Tunnel', 'Cinematic Cookie', 'STRANDS',
       'His light tunnel in his FRAGMENTS colours: warm amber tips against teal-black hairs, flown faster with a '
       'surge on every beat, more of the tips lit, the disc at the end glowing orange through the haze',
       look='HAIR_TUNNEL', env='VOID', palette='EMBER',
       layers={'Tip Share': 0.16, 'Speed (metres per beat)': 5.0, 'Ease': 2.0, 'Lean': 0.7, 'Light Speed': 60.0,
               'Turbulence': 0.5, 'Disc Glow': 8.0},
       mat={'*': {'MX Accent': '#ff8a2a', 'MX Hot': '#ffe7c4', 'MX Hair': '#7d9a9c', 'MX Disc': '#ffb36b'}},
       rig=('CC_TWOTONE', {'end_W': 16000.0, 'end_at': 57.0, 'end_color': '#ffb36b', 'haze': 0.016,
                           'lift': (0.95, 1.0, 1.04), 'gain': (1.06, 1.0, 0.93), 'lights': CC_NEAR}))
# (v36, round 9 on Light Tunnel: "can we do a variant of this thats a moving tunnel, having right turns and
# ups/downs. looking sick")
preset('CC_LIGHTWIND', 'Winding Tunnel', 'Cinematic Cookie', 'STRANDS',
       'His light tunnel set moving: the hair-lined tube swinging away round long turns to the sides and rising and '
       'falling as you race down it toward the white disc - its light and glow swinging round with it - a random few '
       'hairs glowing blue at the tips, every hit racing down it as a band of lit tips, the bass twisting the hairs - '
       'two tones and black',
       look='HAIR_TUNNEL', env='VOID', palette='STEEL',
       layers={'Wind': 1.0, 'Turn': 5.0, 'Rise': 3.0, 'Wavelength': 70.0, 'Speed (metres per beat)': 3.5},
       mat={'*': {'MX Accent': '#3f8cff', 'MX Hot': '#e8f4ff'}},
       rig=('CC_TWOTONE', {'end_W': 6000.0, 'end_follow': True, 'haze': 0.012, 'lights': CC_NEAR}))
# (v36: his Abstract Light Tunnel shot as his render has it - thick slate-blue feathers, lit grey by the disc)
preset('CC_HYPERTUNNEL', 'Hyperspace Tunnel', 'Cinematic Cookie', 'STRANDS',
       'His abstract light tunnel as his render shows it: thick slate-blue feathers of hair packed down the tube and '
       'reaching in toward you, a few tipped pale blue, lit grey by the white disc burning at the far end, raced down '
       'through a 14 mm lens; every hit a band of lit tips racing down it, the bass twisting the feathers',
       look='HAIR_TUNNEL', env='VOID', palette='STEEL',
       layers={'Feathers': 1.0, 'Hairs': 30000, 'Thickness': 0.065, 'Hair Length': 0.8, 'Lean': 0.5,
               'Turbulence': 0.35, 'Tip Share': 0.06, 'Tip Length': 0.45, 'Rest': 0.3, 'Hair Glow': 0.0,
               'Disc Glow': 20.0},
       mat={'*': {'MX Accent': '#a8d4ff', 'MX Hot': '#d6ecff', 'MX Hair': '#a3b3c6'}},
       rig=('CC_TWOTONE', {'end_W': 30000.0, 'end_at': 57.0, 'haze': 0.018, 'lights': CC_NEAR,
                           'cam_lights': ({'name': 'Fill', 'color': '#d8e2ee', 'W': 1400.0, 'at': (0.0, 0.3, -2.0),
                                           'ch': 'kick', 'rest': 0.85, 'react': 0.25, 'radius': 1.0, 'fog': 0.1},
                                          {'name': 'Back', 'color': '#c8d4e4', 'W': 600.0, 'at': (0.0, 0.0, 1.2),
                                           'ch': 'kick', 'rest': 0.9, 'react': 0.15, 'radius': 1.0, 'fog': 0.0})}))
preset('CC_WIRES', 'Wire Abstract', 'Cinematic Cookie', 'STRANDS',
       'His dark sci-fi abstract: long white wires twisted by turbulence crossing all round you, drifting slowly, '
       'lit only by a red light that flares on the kick and a blue one on the snare - the bass wringing them',
       look='HAIR_TUNNEL', env='VOID', palette='MOON',
       layers={'Hairs': 5000, 'Radius': 3.2, 'Hair Length': 3.8, 'Lean': 0.0, 'Turbulence': 2.2,
               'Turbulence Size': 2.2, 'Flow': 0.15, 'Bass Twist': 1.2, 'Thickness': 0.012, 'Tip Share': 0.0,
               'Disc': 0.0, 'Speed (metres per beat)': 0.4, 'Fade (m)': 30.0, 'Length': 40.0, 'Hair Glow': 0.25,
               'Segments': 18},
       mat={'*': {'MX Hair': '#e6e9ec', 'MX Roughness': 0.55}},
       cam={'lens': 12.0},
       rig=('CC_TWOTONE', {'haze': 0.01, 'exposure': -0.2,
                           'lights': ({'name': 'Red', 'color': '#ff2a1a', 'W': 4000.0, 'at': (-1.1, 3.5, 0.9),
                                       'ch': 'kick', 'rest': 0.45, 'react': 1.0},
                                      {'name': 'Blue', 'color': '#2f5bff', 'W': 4000.0, 'at': (1.3, 6.0, -0.2),
                                       'ch': 'snare', 'rest': 0.45, 'react': 1.0})}))
# ------------------------------------------------------------------------------------ Eduard_ov
ED_SCREEN = {'screen_at': (0.0, 33.8, 3.15), 'screen_aim': (0.0, 0.0, 1.8), 'screen_size': (9.0, 5.1)}
preset('ED_G6', 'G6 Cathedral', 'Eduard_ov', 'SCENE',
       'His G6: a gothic hall of pointed arches flown slowly toward a giant LED wall, the arches\' inner outlines '
       'glowing red - every hit running down them one after another - the wall showing his flat graphics (target '
       'rings, nested diamonds, twin rings on the kick and snare, the spectrum as bars, a sun, the waveform), a new '
       'one every bar and every two beats in a drop, spark fountains along the stage spraying on the kick, a black '
       'mirror floor; his punchy cathedral grade',
       look='LED_CATHEDRAL', env='VOID', palette='BLOOD',
       mat={'*': {'MX Accent': '#ff2a1a', 'MX Hot': '#fff2ea'}},
       rig=('ED_PUNCHY', dict(ED_SCREEN, style='cathedral', screen_W=14000.0, screen_color='#ff4a32', haze=0.01,
                              exposure=-0.2)))
preset('ED_G6GOLD', 'Gold Cathedral', 'Eduard_ov', 'SCENE',
       'His G6 in gold: lancet arches flown toward the LED wall, its graphics in gold changing every two beats, six '
       'fountains of sparks along the stage, the outlines flaring white on the hits',
       look='LED_CATHEDRAL', env='VOID', palette='GOLD',
       layers={'Pointed': 1.15, 'Springing': 3.2, 'Fountains': 6, 'Sparks': 360, 'Screen Glow': 3.6,
               'Change Every (beats)': 2.0, 'In the Drop': 1.0, 'Hit Glow': 2.8},
       mat={'*': {'MX Accent': '#ffa200', 'MX Hot': '#fff3d0', 'MX Spark': '#ffd27a'}},
       rig=('ED_PUNCHY', dict(ED_SCREEN, style='cathedral', screen_W=14000.0, screen_color='#ffb547', haze=0.01,
                              exposure=-0.2)))
# ------------------------------------------------------------------------------------ Max Hay
MH_SHAFT_RIG = {'key_at': (0.0, 64.0, 0.0), 'key_aim': (0.0, 0.0, 0.0), 'key_W': 120000.0, 'key_cone': 30.0,
                'key_color': '#e2ebff', 'haze': 0.008, 'haze_center': (0.0, 36.0, 0.0), 'haze_size': (6.6, 84.0, 6.6),
                'dust': False, 'fill_W': 90.0}
preset('MH_SHAFT', 'Industrial Shaft', 'Max Hay', 'MOD_ARRAY',
       'His industrial shaft looked up through a 15 mm lens: flown up past rusty riveted walls, a walkway round them '
       'every level, girders across, pipes up the walls, toward the bright opening at the top whose cold light pours '
       'down through his fog; a cage lamp on every wall of every walkway carrying the music up the shaft, warm on the '
       'rust - teal shadows, warm lights',
       look='SHAFT', env='VOID', palette='EMBER',
       mat={'*': {'MX Accent': '#ff9a3c', 'MX Hot': '#fff0d8'}},
       rig=('MH_KEY', MH_SHAFT_RIG))
preset('MH_SHAFTRED', 'Emergency Shaft', 'Max Hay', 'MOD_ARRAY',
       'His shaft in an emergency: the opening above gone dim, red cage lamps flaring up the shaft on the hits and '
       'falling back to nothing between them, the rust lit red as they pass',
       look='SHAFT', env='VOID', palette='BLOOD',
       layers={'Rest': 0.12, 'Hit Glow': 3.2, 'Lamp Light': 0.7, 'Opening Glow': 5.0, 'Light Speed': 40.0,
               'Speed (levels per beat)': 0.35},
       mat={'*': {'MX Accent': '#ff2a14', 'MX Hot': '#ffd2c4', 'MX Lamp': '#ff2a14'}},
       rig=('MH_KEY', dict(MH_SHAFT_RIG, key_W=40000.0)))
# ------------------------------------------------------------------------------------ Neb Motion
preset('NB_TESSERACT', 'Wire Tesseract', 'Neb Motion', 'MESH_CUBE',
       'His wire tesseract: a glowing hypercube - sixteen white orbs, thirty-two cyan edges - turning through the '
       'fourth dimension, the turn stepping on every beat and wrenched further by the kick, the inner cube swelling '
       'out through the outer; each edge its band, the orbs flashing on the hits, a second one nested inside turning '
       'the other way - his neon finish',
       look='TESSERACT', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#2fd8ff', 'MX Hot': '#ffffff'}},
       rig=('NB_NEON', {}))
# (v36, round 9 on Wire Tesseract: "can we give this one the green crt and blue crt look? could we also have one
# with crt huds and this as a tunnel")
preset('NB_TESSGREEN', 'Tesseract Green CRT', 'Neb Motion', 'MESH_CUBE',
       'His wire tesseract on an old green HUD tube: the hypercube turning through the fourth dimension in mono green '
       'phosphor, stepping on every beat and wrenched by the kick, the inner cube swelling out through the outer, the '
       'orbs flaring on the hits - scan lines, a curved tube, the glow bleeding',
       look='TESSERACT', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#d8ffe8', 'MX Hot': '#ffffff'}},
       rig=('NB_NEON', {}), vfx='HUD_GREEN')
preset('NB_TESSBLUE', 'Tesseract Blue CRT', 'Neb Motion', 'MESH_CUBE',
       'His wire tesseract on a muted blue tube: the hypercube turning through the fourth dimension in a dull slate '
       'blue, stepping on every beat and wrenched by the kick, the orbs flaring on the hits - scan lines, a curved '
       'tube, the colour drained',
       look='TESSERACT', env='VOID', palette='STEEL',
       mat={'*': {'MX Accent': '#2f6dff', 'MX Hot': '#a9ccff'}},
       rig=('NB_NEON', {}), vfx='CRT_BLUE')
# (v38: Tesseract HUD Tunnel dropped in round 11)
preset('NB_TESSERACT3', 'Nested Tesseracts', 'Neb Motion', 'MESH_CUBE',
       'Three tesseracts one inside another in his magenta, each turning through the fourth dimension the other way, '
       'twice as fast and stepping harder on the beat, the edges hot pink, the orbs white',
       look='TESSERACT', env='VOID', palette='TOXIC',
       layers={'Nested': 3, 'Nest Scale': 0.58, 'Turns per Bar': 0.25, 'Beat Turn': 0.125, 'Kick Wrench': 0.12,
               'Thickness': 0.007},
       mat={'*': {'MX Accent': '#ff2fb4', 'MX Hot': '#ffe6f6'}},
       rig=('NB_NEON', {}))
# (v36: Fusion Core dropped in round 9 - its Look stays)
preset('NB_FUSIONICE', 'Ice Core', 'Neb Motion', 'SHADING_WIRE',
       'The fusion core run cold: an icy blue plasma core, the cage flung wider open on the hits, the rims cyan, a '
       'pair of lights giving the plates their form - blue above, pink below',
       look='FUSION_CORE', env='VOID', palette='STEEL',
       layers={'Open': 0.35, 'Kick Open': 1.0, 'Beat Turn': 0.25, 'Dissolve': 0.25, 'Snare Break': 0.55},
       mat={'*': {'MX Accent': '#4fd0ff', 'MX Hot': '#f0fbff', 'MX Core': '#3fa8ff'}},
       rig=('NB_NEON', {'core_W': 500.0, 'core_color': '#5fbfff', 'core_radius': 0.3, 'haze': 0.04,
                        'haze_size': (10.0, 10.0, 8.0), 'pair': ('#2f6bff', '#ff3d9a'), 'pair_W': 600.0}))
# ------------------------------------------------------------------------------------ XVNI
DUNGEON_RIG = {'moon': False, 'practical': False, 'ground': False, 'haze': 0.02, 'haze_color': '#d9b48c',
               'haze_center': (0.0, 14.0, 0.0), 'haze_size': (4.0, 40.0, 5.0), 'fill_W': 50.0, 'exposure': -0.5}
preset('XV_DUNGEON', 'Dungeon Walk', 'XVNI', 'LIGHT_POINT',
       'His DUNGEON: a torch-lit corridor of old stone blocks under a barrel vault, arch ribs across it, the wet '
       'flagstones mirroring the flames, walked down a step a beat with the head bobbing; the torches either side '
       'flickering with their bands and flaring one after another as each hit runs down the corridor - dithered',
       look='DUNGEON', env='VOID', palette='EMBER',
       rig=('XV_MOON', dict(DUNGEON_RIG, lights=({'name': 'Torch', 'color': '#ff8a2a', 'W': 70.0,
                                                   'at': (0.9, 0.3, -4.5), 'ch': 'mix', 'rest': 0.8,
                                                   'react': 0.3},))),
       vfx='XVNI_DUNGEON')
preset('XV_DUNGEONTEAL', 'Spirit Torches', 'XVNI', 'LIGHT_POINT',
       'His dungeon lit by spirit fire: teal flames down the corridor (his Let go / DungeonCrawler teal) against the '
       'old amber stone, the corridor walked slower, the flames flaring brighter on the hits - dithered',
       look='DUNGEON', env='VOID', palette='SICK',
       layers={'Speed (metres per beat)': 0.6, 'Hit Glow': 1.8, 'Torch Glow': 3.0},
       mat={'*': {'MX Accent': '#2fd0a0', 'MX Hot': '#d8fff2', 'MX Torch': '#2fd0a0'}},
       rig=('XV_MOON', dict(DUNGEON_RIG, haze_color='#9fd8c8', lights=({'name': 'Torch', 'color': '#2fd0a0',
                                                                        'W': 60.0, 'at': (0.9, 0.3, -4.5), 'ch': 'mix',
                                                                        'rest': 0.8, 'react': 0.3},))),
       vfx='XVNI_DUNGEON')
# ==================================================================================== v36: Cinematic Cookie's shots
# (round 9: "make each of these screenshots into its own audio reactive preset from cinematic cookie")
CC_FILM = {'haze': 0.0, 'lift': (1.0, 1.0, 1.0), 'gain': (1.0, 1.0, 1.0)}
preset('CC_MEMORYSMEAR', 'Memory Smear', 'Cinematic Cookie', 'IMAGE_DATA',
       'His FRAGMENTS memory (3:49): a family photo - a figure in a garden, yellow-green leaves, a grey roof, an '
       'orange post - pushed out along its depth and filmed from just above the point it is projected from, so every '
       'pulled pixel hangs down as a streak; the bass lifts the camera and the memory pulls apart into longer streaks, '
       'coming back together in the quiet, the kick pulls the curtains further, the snare crumbles a share into '
       'drifting points, dark motes and warm specks hanging in front',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER',
       rig=('CC_TWOTONE', dict(CC_FILM, world='#000302', exposure=-0.3, glare='Bloom', bloom=0.25, threshold=0.85,
                               size=0.6, vignette=0.35, grain=0.05)))
preset('CC_MEMORYCRUMBLE', 'Crumbling Memory', 'Cinematic Cookie', 'IMAGE_DATA',
       'His memory smear at 4:10, crumbling: the photo held nearly whole while a share of it breaks into drifting '
       'points - more of it on every snare - the curtains pulled long on the kick',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER',
       layers={'Dissolve': 0.22, 'Snare Dissolve': 0.45, 'Lift': 0.15, 'Bass Lift': 0.45, 'Kick Pull': 1.4},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#000302', exposure=-0.3, glare='Bloom', bloom=0.3, threshold=0.8,
                               size=0.6, vignette=0.35, grain=0.05)))
# (v37, round 10 on Memory Smear: "is it possible to be able to upload your own custom PNG for this one as a preset?
# can we also do some variations with this effect+ other effects" - Your Picture on the Look; the smear through other
# artists' effect chains)
SMEAR_RIG = ('CC_TWOTONE', dict(CC_FILM, world='#000302', exposure=-0.3, glare='Bloom', bloom=0.25, threshold=0.85,
                                size=0.6, vignette=0.35, grain=0.05))
preset('CC_SMEARTAPE', 'Taped Memory', 'Cinematic Cookie', 'IMAGE_DATA',
       'His memory smear found on an old camcorder tape (wo1fs\' tape): the photo pulled apart into hanging streaks '
       'on the bass, soft and bleeding late, the tracking tearing through it on the snare as a share crumbles away '
       '(any picture of yours: Your Picture on the Look)',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER', layers={'Snare Dissolve': 0.45},
       rig=SMEAR_RIG, vfx='WOLFS_TAPE')
preset('CC_SMEARCRT', 'Memory on CRT', 'Cinematic Cookie', 'IMAGE_DATA',
       'His memory smear on an old blue CRT: the photo\'s streaks in phosphor blue, scan lines across the curved '
       'glass, the memory pulling apart on the bass and coming back in the quiet, crumbling on the snare (any picture '
       'of yours: Your Picture on the Look)',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER', layers={'Lift': 0.45, 'Bass Lift': 0.7},
       rig=SMEAR_RIG, vfx='CRT_BLUE')
preset('CC_SMEARRAYS', 'Memory Rays', 'Cinematic Cookie', 'IMAGE_DATA',
       'His memory smear with his light shafts: rays pouring out of the photo\'s brightest parts across the hanging '
       'streaks and the motes, flaring on every hit, the memory pulled long on the kick (any picture of yours: Your '
       'Picture on the Look)',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER', layers={'Kick Pull': 1.4, 'Photo Flash': 0.6, 'Specks': 120},
       rig=SMEAR_RIG, vfx='CC_SUNRAYS')
preset('CC_SMEARKALEIDO', 'Memory Kaleidoscope', 'Cinematic Cookie', 'IMAGE_DATA',
       'His memory smear turned through a six-way kaleidoscope you fly forward into: the photo and its hanging '
       'streaks flowing toward you for ever, mirrored into a turning flower of memory, pulling apart on the bass, '
       'crumbling on the snare (any picture of yours: Your Picture on the Look)',
       look='MEMORY_SMEAR', env='VOID', palette='EMBER', layers={'Lift': 0.5, 'Bass Lift': 0.8},
       rig=SMEAR_RIG, vfx='KALEIDO_FLOW')
preset('CC_MEMORYSEALOW', 'Low Pass', 'Cinematic Cookie', 'LIGHT_AREA',
       'His sea of rooms at 6:16: flown low over the lit rooms, the walls and props passing close under you, the '
       'rings of lamps spreading out on the hits',
       look='MEMORY_SEA', env='VOID', palette='EMBER',
       layers={'Field': 120.0, 'Speed (metres per beat)': 4.0, 'Light Speed': 90.0},
       cam={'radius': 48.0, 'height': 36.0, 'lens': 35.0, 'drift': 1.5},
       rig=('CC_TWOTONE', dict(CC_FILM, sun_W=0.15, sun_color='#99b3ff', sun_el=40.0, sun_az=120.0, exposure=-0.4,
                               glare='Bloom', bloom=0.9, threshold=0.45, size=0.75, vignette=0.4, grain=0.04)))
preset('CC_MEMORYSCATTER', 'Memory Scatter', 'Cinematic Cookie', 'OUTLINER_OB_GROUP_INSTANCE',
       'His abstraction of memories: a few photo-textured low-poly things - chairs, tables, lamps, doors, shelves - '
       'hanging in the air of a long dark corridor, drifting with the bars, flown down; every beat snaps each one an '
       'eighth of a turn round its own axis, the kick pushing it further, each rocking with its band on the beat, a '
       'few glowing faintly as each hit runs down the corridor; one lamp over your shoulder, his haze',
       look='MEMORY_SCATTER', env='VOID', palette='EMBER',
       layers={'Layers': 1, 'Keep': 0.32, 'Spacing': 1.3, 'Float': 1.0, 'Bob': 0.3, 'Push': 0.0, 'Kick Push': 0.0,
               'Spin': 0.0, 'Kick Spin': 0.06, 'Beat Turn': 0.125, 'Beat Snap': 5.0, 'Band Rock': 0.45,
               'Prop Scale': 0.6},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#05080c', haze=0.035, haze_color='#b9c8dc',
                               haze_center=(0.0, 18.0, 0.0), haze_size=(10.0, 44.0, 10.0),
                               cam_lights=({'name': 'Lamp', 'color': '#ffe9cf', 'W': 260.0, 'at': (0.4, 1.2, 1.0),
                                            'ch': 'kick', 'rest': 0.85, 'react': 0.3},),
                               lights=({'name': 'Far', 'color': '#cfe0ff', 'W': 2500.0, 'at': (0.0, 26.0, 1.5),
                                        'ch': 'bass', 'rest': 0.8, 'react': 0.4, 'radius': 0.5},),
                               exposure=0.0, glare='Bloom', bloom=0.35, threshold=0.9, size=0.6, vignette=0.45)))
preset('CC_LIGHTRAYS', 'Light Rays', 'Cinematic Cookie', 'LIGHT_SUN',
       'His Fusion Rays on the memory scatter: a cold shaft of floating furniture flown up through, the cyan ones '
       'glowing with their bands, every bright prop shedding a long shaft of light straight down from far above the '
       'frame - longer and brighter on the kick',
       look='MEMORY_SCATTER', env='VOID', palette='STEEL',
       layers={'Width': 3.6, 'Layers': 2, 'Glow Share': 0.3, 'Rest': 0.5, 'Hit Glow': 2.2, 'Band Glow': 1.4,
               'Speed (metres per beat)': 1.0, 'Floor': 0.0},
       mat={'*': {'MX Accent': '#5fe3ff', 'MX Hot': '#e6fbff', 'MX Glow': 1.6}},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#000609', haze=0.004, haze_color='#bfe8ff',
                               haze_center=(0.0, 18.0, 0.0), haze_size=(6.0, 44.0, 6.0),
                               lights=({'name': 'Top', 'color': '#b3e6ff', 'W': 3000.0, 'at': (0.0, 30.0, 0.0),
                                        'ch': 'kick', 'rest': 0.8, 'react': 0.4, 'radius': 0.25},),
                               exposure=-0.1, glare='Bloom', bloom=0.3, threshold=0.9, size=0.6, vignette=0.35)),
       vfx='CC_RAYS')
preset('CC_LIGHTBURST', 'Light Burst', 'Cinematic Cookie', 'LIGHT_SUN',
       'His THOUGHT EXPERIENCE burst (0:22): a blinding white light bursting inside rolling grey-blue smoke over a '
       'black mirror floor, the thin smoke round it glowing, rays streaming out, dust drifting past as bokeh; the '
       'burst swelling on the kick and the bass and in the drop, the smoke rolling faster with the bass and tearing '
       'open on the snare',
       look='LIGHT_BURST', env='VOID', palette='STEEL',
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.3, glare='Bloom', bloom=0.3, threshold=1.0, size=0.5,
                               vignette=0.45, grain=0.05)),
       vfx='CC_BURSTRAYS')
preset('CC_GOLDENBURST', 'Golden Burst', 'Cinematic Cookie', 'LIGHT_SUN',
       'His light burst at sunrise: warm amber smoke and a golden core over the mirror floor, the burst flaring on the '
       'kick, the smoke torn open on the snare',
       look='LIGHT_BURST', env='VOID', palette='GOLD',
       layers={'Kick Burst': 0.9, 'Snare Tear': 0.16},
       mat={'*': {'MX Smoke': '#e3b98a', 'MX Core': '#fff0d0'}},
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.3, glare='Bloom', bloom=0.35, threshold=1.0, size=0.55,
                               vignette=0.45, grain=0.05, gain=(1.04, 1.0, 0.94))),
       vfx='CC_BURSTRAYS')
# (v38: Line World dropped in round 11 - its Look stays, for Twisted Room and Wireframe Neon)
preset('CC_LINEROOM', 'Twisted Room', 'Cinematic Cookie', 'MOD_SIMPLEDEFORM',
       'His line world at 5:33: a wider, shorter room twisted 720 degrees through the fisheye, the view turning '
       'steadily with the beat, the lines flaring as each hit runs down it',
       look='LINE_WORLD', env='VOID', palette='STEEL',
       layers={'Width': 5.0, 'Height': 4.0, 'Twist': 720.0, 'Twist Length': 30.0, 'Roll per Beat': 10.0,
               'Speed (metres per beat)': 1.0},
       rig=('CC_TWOTONE', dict(CC_FILM, view='Standard', look='None', exposure=0.0, glare='Fog Glow', bloom=0.35,
                               threshold=0.5, size=0.45, vignette=0.3, grain=0.05, dispersion=0.0)))
preset('CC_LINENEON', 'Wireframe Neon', 'Cinematic Cookie', 'MOD_SIMPLEDEFORM',
       'His line world as a glowing wireframe on a dull blue CRT: every line of the twisted corridor showing through '
       'the fisheye, thicker and brighter, blooming on the hits, the twist breathing slowly with the bass - scan lines, '
       'a curved tube, the colour drained to slate blue',
       look='LINE_WORLD', env='VOID', palette='STEEL',
       layers={'Solid': 0.0, 'Line': 0.009, 'Hit Glow': 3.0, 'Rest': 0.9},
       mat={'*': {'MX Line Color': '#cfe0ff'}},
       rig=('CC_TWOTONE', dict(CC_FILM, view='Standard', look='None', exposure=0.0, glare='Bloom', bloom=0.8,
                               threshold=0.5, size=0.3, vignette=0.3, grain=0.04, dispersion=0.0)),
       vfx='CRT_BLUE')
preset('CC_POINTSCAN', 'Point Cloud Scan', 'Cinematic Cookie', 'OUTLINER_OB_POINTCLOUD',
       'His point cloud: a bust as ninety thousand fine dots of its own colour - skin, dark hair, a striped shirt - '
       '(or any 3D model of yours: drop the file on the viewport) - a share '
       'of them flung sideways into drifting streaks where a slow mask lets them, the bass flinging more, the kick '
       'further, every other snare a new set of streaks; in blue-tinted fog with one area lamp',
       look='POINT_SCAN', env='VOID', palette='STEEL',
       layers={'Dot Size': 0.0016, 'Points': 90000},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#0b1422', haze=0.6, haze_color='#a9c4ff', haze_center=(0.0, 0.0, 0.2),
                               haze_size=(3.0, 3.0, 2.0), anisotropy=0.3,
                               lights=({'name': 'Lamp', 'color': '#c8d9ff', 'W': 60.0, 'at': (0.6, -0.8, 1.2),
                                        'ch': 'kick', 'rest': 0.9, 'react': 0.2, 'radius': 0.4},),
                               exposure=-0.2, glare='Bloom', bloom=0.3, threshold=0.9, size=0.6, vignette=0.4,
                               grain=0.05)))
preset('CC_POINTEMBERS', 'Rising Scan', 'Cinematic Cookie', 'OUTLINER_OB_POINTCLOUD',
       'His point cloud with the fling turned up (his Combine XYZ on Z): the bust\'s dots rising off it like embers, '
       'more of them on the bass, higher on the kick, in denser fog',
       look='POINT_SCAN', env='VOID', palette='STEEL',
       layers={'Direction': 1, 'Stream Share': 0.45, 'Strength': 0.8},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#0b1422', haze=1.0, haze_color='#a9c4ff', haze_center=(0.0, 0.0, 0.4),
                               haze_size=(3.0, 3.0, 2.4), anisotropy=0.3,
                               lights=({'name': 'Lamp', 'color': '#c8d9ff', 'W': 60.0, 'at': (0.6, -0.8, 1.2),
                                        'ch': 'kick', 'rest': 0.9, 'react': 0.2, 'radius': 0.4},),
                               exposure=-0.2, glare='Bloom', bloom=0.3, threshold=0.9, size=0.6, vignette=0.4,
                               grain=0.05)))
preset('CC_WIREPANO', 'Wire Panorama', 'Cinematic Cookie', 'STRANDS',
       'His dark sci-fi abstract as he rendered it: you inside a tube of turbulent wires running past you, seen '
       'through a 360-degree equirectangular camera - the tube\'s far end a dark hole in the middle - its turns '
       'sliding along it and surging on every kick, the whole panorama panning slowly sideways; lit only by a red '
       'light flaring on the kick and a blue one on the snare, the bass twisting the wires',
       look='WIRE_TANGLE', env='VOID', palette='BLOOD',
       layers={'Layout': 2, 'Bundles': 30, 'Wires': 80, 'Segments': 70, 'Wire Length': 30.0, 'Root Size': 0.3,
               'Turbulence': 1.8, 'Turbulence Size': 1.0, 'Tube Radius': 1.1, 'Thickness': 0.004, 'Spin': 0.02,
               'Slide': 0.5, 'Kick Slide': 0.6},
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.2, glare='Bloom', bloom=0.5, threshold=0.8, size=0.6,
                               vignette=0.25, grain=0.05)))
preset('CC_LENSWIRES', 'Lens Wires', 'Cinematic Cookie', 'STRANDS',
       'His secret camera setting: tall smoky plumes of hair-grown wires rising off big lumpy mounds in the dark, '
       'seen through an equirectangular lens, each lit from its roots by a lavender light swelling on the kick, the '
       'wires sweeping up and fraying apart as they rise, writhing slowly with the bass - the view held still',
       look='WIRE_TANGLE', env='VOID', palette='STEEL',
       # (v38 build, round 11 "something is off about size and motion": tall plumes all round you rising off the
       # mounds at the bottom of the panorama to its top, each a rope of wires bending slowly as one and fraying a
       # little at its crown, as his frame - not the tangle of wires flying every way the strong turbulence made)
       layers={'Layout': 1, 'Bundles': 5, 'Wires': 160, 'Segments': 56, 'Wire Length': 6.0, 'Spread': 1.6,
               'Root Size': 0.6, 'Turbulence': 0.9, 'Turbulence Size': 1.6, 'Flow': 0.04, 'Bass Twist': 0.3,
               'Spin': 0.0, 'Fray': 0.5, 'Thickness': 0.0025, 'Light A': 2.6, 'Light B': 0.0, 'Light Reach': 1.8,
               'Wire Glow': 0.004, 'Ground': -1.8},
       mat={'*': {'MX Accent': '#7d7dff', 'MX Hot': '#7d7dff'}},
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.2, glare='Bloom', bloom=0.5, threshold=0.8, size=0.6,
                               vignette=0.25, grain=0.05)))
preset('CC_FISHWIRES', 'Fisheye Wires', 'Cinematic Cookie', 'STRANDS',
       'His lens demo: the lavender wires through a wide fisheye - the tangle bent into a ball, '
       'lit from its heart on the kick',
       look='WIRE_TANGLE', env='VOID', palette='STEEL',
       layers={'Lens': 1, 'Fisheye Lens': 12.4, 'Fisheye FOV': 220.0, 'Light A At': (0.0, 0.0, 0.0), 'Light A': 1.0,
               'Light B': 0.0, 'Light Reach': 0.6, 'Spread': 0.5, 'Wires': 110, 'Turbulence': 1.6,
               'Wire Glow': 0.004, 'Root Clear': 0.8},
       mat={'*': {'MX Accent': '#7d7dff', 'MX Hot': '#7d7dff'}},
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.2, glare='Bloom', bloom=0.5, threshold=0.8, size=0.6,
                               vignette=0.25, grain=0.05)))
preset('CC_STREAKWIRES', 'Streak Lens', 'Cinematic Cookie', 'STRANDS',
       'His "Netflix intro": the equirectangular lens with its latitude closed to 0, every column of the picture one '
       'vertical streak of what the horizon sees - the wires as a curtain of coloured light lines, flaring on the hits',
       look='WIRE_TANGLE', env='VOID', palette='STEEL',
       layers={'Lens': 3, 'Light A At': (0.0, 0.0, 0.0), 'Light A': 1.6, 'Light B': 0.0, 'Light Reach': 0.8,
               'Spread': 0.5, 'Wires': 110, 'Root Clear': 0.8},
       mat={'*': {'MX Accent': '#7d7dff', 'MX Hot': '#7d7dff'}},
       rig=('CC_TWOTONE', dict(CC_FILM, exposure=-0.2, glare='Bloom', bloom=0.5, threshold=0.8, size=0.6,
                               vignette=0.25, grain=0.05)))
# (v38 build: the sun 3 degrees across, not the real half degree - at the plain's resolution a hard raking light drew
# every crater rim's shadow as a row of saw teeth)
MOON_RIG = dict(CC_FILM, sun_W=4.0, sun_color='#fff6ec', sun_el=15.0, sun_az=-115.0, sun_angle=3.0, view='AgX',
                look='None', exposure=0.0, glare='Bloom', bloom=0.25, threshold=1.0, size=0.5, vignette=0.35,
                grain=0.04, dispersion=0.0)
preset('CC_MOONSURFACE', 'Moon Surface', 'Cinematic Cookie', 'WORLD_DATA',
       'His procedural moon: a plain cratered by big craters with his sharp rims, smaller ones inside them and a fine '
       'lumpy noise, one great crater in the middle, black sky, a low sun raking across; on every beat a glowing rock '
       'falls in on its tail and lands as the beat does - a ball of light, a fresh crater blooming, bigger with the '
       'kick - the camera circling the crater',
       look='MOON_SURFACE', env='VOID', palette='STEEL',
       layers={'Threshold': -1.0, 'Min Strength': 0.55, 'Dust': 0, 'Meteors': 6, 'Meteor Size': 1.8,
               'Crater Size': 4.2, 'Fall Speed': 70.0, 'Fall Time': 0.55, 'Spread': 40.0, 'Flash': 45.0},
       rig=('CC_TWOTONE', MOON_RIG))
preset('CC_MOONEARTH', 'Earthrise', 'Cinematic Cookie', 'WORLD_DATA',
       'His moon at the terminator: the plain low in a raking sun - great craters, fine lumpy dust - the Earth hanging '
       'half lit in the black sky, the camera swinging back and forth over the plain; a glowing rock falling in on '
       'every beat and landing with it, bursting in a ball of light and a fresh crater',
       look='MOON_SURFACE', env='VOID', palette='STEEL',
       layers={'Spread': 35.0, 'Meteor Size': 1.4, 'Threshold': -1.0, 'Min Strength': 0.5, 'Dust': 0,
               'Crater Size': 5.5, 'Fall Time': 0.6},
       cam={'radius': 52.0, 'height': 17.0, 'target_z': 19.0, 'lens': 28.0, 'orbit_range': 24.0,
            'bars_per_orbit': 8.0},                 # (low, the Earth in view; the swing a loop of eight bars)
       rig=('CC_TWOTONE', dict(MOON_RIG, sun_el=10.0, sun_az=-95.0, sun_W=6.0,
                               sky={'stops': [(-1.0, '#000000'), (1.0, '#000000')], 'sun_dir': (0.05, 1.0, 0.2),
                                    'sun_color': '#7fb4ff', 'sun_size': 3.4, 'sun_strength': 3.0, 'halo': 0.0,
                                    'ambient': 0.0, 'planet': {'strength': 1.7}})))
SKY_SUNSET = {'stops': [(-1.0, '#07070d'), (-0.03, '#1f1418'), (0.0, '#ff9b4f'), (0.04, '#e7a173'),
                        (0.1, '#a99bc4'), (0.3, '#7f93d6'), (1.0, '#4b62b4')],
              'sun_dir': (0.0, 1.0, 0.004), 'sun_color': '#ffdcae', 'sun_size': 0.8, 'sun_strength': 25.0,
              'halo': 0.9, 'ambient': 0.2}
preset('CC_CLOUDSKY', 'Volumetric Sky', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His procedural sky at sunset: cloud cut from his 4D noise by a hard threshold, lit from behind by the sun on '
       'the horizon - their edges burning orange, their bodies purple-grey - streaming overhead faster with the bass, '
       'the edges flaring on the kick, the sky deepening in the drop',
       look='CLOUD_SKY', env='VOID', palette='EMBER',
       rig=('CC_TWOTONE', dict(CC_FILM, sky=SKY_SUNSET, view='AgX', look='None', exposure=-0.2, glare='Bloom',
                               bloom=0.4, threshold=1.0, size=0.6, vignette=0.3, grain=0.03)),
       vfx='CC_SUNRAYS')
preset('CC_SKYRAISED', 'Sun Raised', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His closing demo: the sun raised to 13 degrees, the clouds lit from the side, white and grey against a pale '
       'sky, streaming over on the bass, flaring on the kick',
       look='CLOUD_SKY', env='VOID', palette='STEEL',
       layers={'Sun': (0.0, 1.0, 0.24), 'Cover': 0.56},
       mat={'*': {'MX Cloud Lit': '#fff4e6', 'MX Cloud Shadow': '#6e7690'}},
       rig=('CC_TWOTONE', dict(CC_FILM, sky={'stops': [(-1.0, '#1a1c22'), (0.0, '#d9dde6'), (0.2, '#9fb3d9'),
                                                       (1.0, '#4a6aa8')], 'sun_dir': (0.0, 1.0, 0.24),
                                             'sun_color': '#fff7ea', 'sun_size': 0.8, 'sun_strength': 30.0,
                                             'halo': 1.0, 'ambient': 0.25},
                               view='AgX', look='None', exposure=-0.4, glare='Bloom', bloom=0.35, threshold=1.0,
                               size=0.6, vignette=0.25, grain=0.03)))
preset('CC_NIGHTSKY', 'Night Sky', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His night sky: the sun gone below the horizon, the clouds dark blue masses with their edges faintly lit, '
       'streaming over on the bass, a glow along the horizon flaring on the kick',
       look='CLOUD_SKY', env='VOID', palette='STEEL',
       layers={'Sun': (0.0, 1.0, -0.08), 'Edge Glow': 0.5},
       mat={'*': {'MX Cloud Lit': '#5a78c8', 'MX Cloud Shadow': '#0c1022'}},
       rig=('CC_TWOTONE', dict(CC_FILM, sky={'stops': [(-1.0, '#020205'), (0.0, '#1e2a4a'), (0.1, '#0c1430'),
                                                       (1.0, '#03050c')], 'sun_dir': (0.0, 1.0, -0.09),
                                             'sun_color': '#8fa8ff', 'sun_size': 4.0, 'sun_strength': 0.0,
                                             'halo': 0.6, 'ambient': 0.15},
                               view='AgX', look='None', exposure=-0.1, glare='Bloom', bloom=0.4, threshold=0.8,
                               size=0.6, vignette=0.35, grain=0.05)))
# (v37, round 10 on Volumetric Sky: "this looks great. can u do the other sky types as well?" - his other skies
# (his_fast, contrails) and two more hours: an overcast sky and a dawn)
preset('CC_SKYFAST', 'Fast Sky', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His fast sky: a 12 mm lens tilted up straight into a sun 4 degrees over the horizon, big clouds racing '
       'overhead - streaming faster still on the bass - their edges burning gold against it, flaring on the kick',
       look='CLOUD_SKY', env='VOID', palette='EMBER',
       layers={'Sun': (0.0, 1.0, 0.0717), 'Cloud Scale': 0.00155, 'Cover': 0.57, 'Flow': 2.2, 'Bass Flow': 2.0,
               'Boil': 0.05, 'Edge Glow': 1.4, 'Kick Flare': 0.8},
       cam={'lens': 12.0, 'target_z': 4.6},
       rig=('CC_TWOTONE', dict(CC_FILM, sky={'stops': [(-1.0, '#0a0a10'), (-0.02, '#2a1a18'), (0.0, '#ffad5e'),
                                                       (0.05, '#f2b07e'), (0.14, '#b9a3c0'), (0.35, '#7f93d6'),
                                                       (1.0, '#4b62b4')], 'sun_dir': (0.0, 1.0, 0.0717),
                                             'sun_color': '#ffd7a8', 'sun_size': 0.8, 'sun_strength': 30.0,
                                             'halo': 1.0, 'ambient': 0.2},
                               view='AgX', look='None', exposure=-0.25, glare='Bloom', bloom=0.45, threshold=1.0,
                               size=0.6, vignette=0.3, grain=0.03)),
       vfx='CC_SUNRAYS')
# (v38: Contrails dropped in round 11)
preset('CC_SKYOVERCAST', 'Overcast Sky', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His sky closed over: heavy grey cloud nearly everywhere, soft and flat, a paler gap now and then where the '
       'sun is behind it - rolling over on the bass, brightening a little on the kick',
       look='CLOUD_SKY', env='VOID', palette='STEEL',
       layers={'Sun': (0.0, 1.0, 0.5), 'Cover': 0.44, 'Cloud Scale': 0.004, 'Layers': 4, 'Edge Glow': 0.25,
               'Kick Flare': 0.6, 'Flow': 0.8, 'Bass Flow': 1.6},
       mat={'*': {'MX Cloud Lit': '#d4d7dd', 'MX Cloud Shadow': '#555a66'}},
       rig=('CC_TWOTONE', dict(CC_FILM, sky={'stops': [(-1.0, '#202227'), (0.0, '#b3b7bf'), (0.3, '#9ca1ab'),
                                                       (1.0, '#7d838f')], 'sun_dir': (0.0, 1.0, 0.5),
                                             'sun_color': '#f2f2f2', 'sun_size': 6.0, 'sun_strength': 1.5,
                                             'halo': 0.8, 'ambient': 0.5},
                               view='AgX', look='None', exposure=-0.3, glare='Bloom', bloom=0.2, threshold=1.0,
                               size=0.6, vignette=0.25, grain=0.04)))
preset('CC_SKYDAWN', 'Dawn Sky', 'Cinematic Cookie', 'OUTLINER_DATA_VOLUME',
       'His sky at dawn: the sun just under the horizon, the clouds rose and lilac on their undersides against a pale '
       'violet sky, their edges glowing pink, streaming over slowly - faster on the bass - flaring on the kick',
       look='CLOUD_SKY', env='VOID', palette='EMBER',
       layers={'Sun': (0.0, 1.0, -0.03), 'Cover': 0.56, 'Edge Glow': 1.1, 'Flow': 0.45, 'Bass Flow': 1.4},
       mat={'*': {'MX Cloud Lit': '#ffb8c4', 'MX Cloud Shadow': '#4a426e'}},
       rig=('CC_TWOTONE', dict(CC_FILM, sky={'stops': [(-1.0, '#0d0a14'), (-0.02, '#3a2436'), (0.0, '#ffb3a0'),
                                                       (0.06, '#f0b6c4'), (0.2, '#b4a6d6'), (0.5, '#7a7cc6'),
                                                       (1.0, '#3c3f8c')], 'sun_dir': (0.0, 1.0, -0.03),
                                             'sun_color': '#ffc2b0', 'sun_size': 2.0, 'sun_strength': 6.0,
                                             'halo': 1.2, 'ambient': 0.25},
                               view='AgX', look='None', exposure=-0.2, glare='Bloom', bloom=0.4, threshold=1.0,
                               size=0.6, vignette=0.3, grain=0.03)))


# ==================================================================================== v38 (round 11)
# "hey great work, can u continue to create variations and also create some new variations of the ones ive rated
# super highly with this new instant dither effect": the variants the round-11 notes asked for, each after the others
# in its artist's group, and the Instant Dither (Krysidian's, the user's instant-dither skill) on the presets rated
# highest across the rounds.
import copy as _copy

from .defaults import PRESETS as _PRESETS


def _again(key, base, label, desc, icon=None, **over):
    """A preset made from another: its spec copied, these keys put over it."""
    lab, artist, ic, _d, spec = _PRESETS[base]
    spec = _copy.deepcopy(spec)
    spec.update(over)
    preset(key, label, artist, icon or ic, desc, **spec)


# ---- Bad Normals: his extrude fractal filling the screen (round 11 on Fractal Ball: "can u use this to build
# repeating structures that encapsulate the entire screen? build an infinite repeating tunnel/sphere with this
# pattern. make a bunch of variations")
def _tunnel_points(lens, ahead, far):
    """His studio's own lights for a flight (the camera stays put, the way flies at it): one at the lens, one ahead,
    a brighter one far down the way - each (colour, W)."""
    return ({'name': 'Lens', 'color': lens[0], 'W': lens[1], 'at': (0.0, 0.3, 0.0), 'radius': 0.3, 'ch': 'kick',
             'rest': 0.9, 'react': 0.2, 'shadow': False},
            {'name': 'Ahead', 'color': ahead[0], 'W': ahead[1], 'at': (0.0, 8.0, 0.0), 'radius': 0.4, 'ch': 'bass',
             'rest': 0.7, 'react': 0.5, 'shadow': True},
            {'name': 'Far', 'color': far[0], 'W': far[1], 'at': (0.0, 24.0, 0.0), 'radius': 0.6, 'ch': 'bass',
             'rest': 0.6, 'react': 0.6, 'shadow': True})


FRACTAL_LIGHTS = ('BN_STUDIO', {'world': '#000000', 'view': 'AgX', 'look': 'AgX - High Contrast', 'exposure': -0.1,
                                'points': _tunnel_points(('#efe6ff', 70.0), ('#c9b6ff', 420.0), ('#ffffff', 900.0)),
                                'bloom': 0.35, 'threshold': 0.8, 'vignette': 0.4, 'grain': 0.08})
FRACTAL_LILAC = {'*': {'MX Accent': '#eac6fa', 'MX Hot': '#ffffff'}}
preset('BN_FRACTALTUNNEL', 'Fractal Tunnel', 'Bad Normals', 'MESH_ICOSPHERE',
       'His fractal ball turned inside out into a tunnel you fly down for ever: its square face grown and shrunk four '
       'times over, tiled round the walls - slate in the crevices, lilac at the tips - each tile growing and glowing '
       'with its band (lows at the floor), every kick pushing the growth out in a ripple that runs away from you down '
       'the tunnel, the walls clicking round a tile on each beat',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 0, 'Radius': 3.0, 'Around': 12, 'Rows': 30, 'Iterations': 4, 'Speed (tiles per beat)': 0.5,
               'Beat Turn': 0.25, 'Depth': 0.75, 'Kick Push': 0.5, 'Spectrum': 0.6},
       mat=FRACTAL_LILAC, rig=FRACTAL_LIGHTS)
preset('BN_FRACTALCORNERS', 'Fractal Corners', 'Bad Normals', 'MESH_ICOSPHERE',
       'His fractal tiles lining a square corridor - floor, walls and ceiling crusted with the shrinking extrusions - '
       'flown down at a tile a beat and whipping round a sharp 90-degree corner on the first beat of every bar, four '
       'corners and back to the start, every tile growing with its band, every kick a ripple of growth running away '
       'from you',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 2, 'Radius': 3.0, 'Around': 6, 'Rows': 40, 'Iterations': 3, 'Speed (tiles per beat)': 1.0,
               'Corners': 1.0, 'Corner Every (beats)': 4.0, 'Turn Beats': 0.5, 'Corner Radius': 7.0,
               'Kick Push': 0.6, 'Spectrum': 0.7},
       mat=FRACTAL_LILAC, rig=FRACTAL_LIGHTS)
preset('BN_FRACTALSPHERE', 'Fractal Sphere', 'Bad Normals', 'MESH_UVSPHERE',
       'Inside his fractal ball: you at the heart of a great sphere whose whole inside is crusted with his extrusions '
       '- tiles of them on every face, slate in the crevices, lilac at the tips - turning slowly round you and a step '
       'further on each beat, each tile growing and glowing with its band, the kick pushing them all toward you, lit '
       'from the middle on his grey',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 1, 'Radius': 7.0, 'Around': 7, 'Iterations': 4, 'Spin (turns per bar)': 0.02,
               'Beat Turn': 0.5, 'Kick Push': 0.7, 'Spectrum': 0.8, 'Depth': 1.1},
       mat=FRACTAL_LILAC,
       cam={'mode': 0, 'radius': 3.0, 'height': 0.9, 'target_z': 0.4, 'lens': 16.0, 'orbit_range': 120.0,
            'bars_per_orbit': 32.0, 'drift': 0.0},
       rig=('BN_STUDIO', {'world': '#000000', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': 0.0,
                          'ambient': ('#404040', 1.0),
                          'points': ({'name': 'Heart', 'color': '#f2eaff', 'W': 2600.0, 'at': (0.0, 0.0, 0.4),
                                      'radius': 0.6, 'ch': 'kick', 'rest': 0.85, 'react': 0.35, 'shadow': True},),
                          'bloom': 0.3, 'threshold': 0.85, 'vignette': 0.3, 'grain': 0.05}))
preset('BN_FRACTALFIELD', 'Fractal Field', 'Bad Normals', 'MESH_GRID',
       'His fractal tiles laid out as a field to the horizon and flown over low: a plain crusted with his shrinking '
       'extrusions rolling toward you for ever, slate in the crevices, lilac at the tips, each tile growing with its '
       'band, every kick a swell of growth running away from you toward the light far ahead',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 3, 'Radius': 12.0, 'Around': 24, 'Rows': 50, 'Iterations': 3, 'Speed (tiles per beat)': 0.5,
               'Depth': 0.35, 'Kick Push': 0.35, 'Spectrum': 0.3, 'Bass Swell': 0.15, 'Fade (m)': 45.0},
       place={'Fractal Tiles': {'loc': (0.0, 0.0, -1.8)}},
       mat=FRACTAL_LILAC, rig=(FRACTAL_LIGHTS[0], dict(FRACTAL_LIGHTS[1], center=(0.0, 0.0, 0.4))))
preset('BN_FRACTALNEON', 'Neon Fractal Tunnel', 'Bad Normals', 'MESH_ICOSPHERE',
       'The fractal tunnel at night: the crevices nearly black, the tips burning magenta and cyan with their bands, '
       'the kick flaring every tip down the tunnel in a ripple that runs away from you, the walls clicking round on '
       'the beat',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 0, 'Radius': 3.0, 'Around': 10, 'Rows': 30, 'Iterations': 4, 'Scale': 0.5,
               'Speed (tiles per beat)': 0.5, 'Beat Turn': 0.25, 'Hit Glow': 3.0, 'Band Glow': 3.0, 'Rest': 0.4},
       mat={'*': {'MX Accent': '#ff3ad8', 'MX Hot': '#56f0ff', 'MX Tone Low': '#0c0a14', 'MX Tone High': '#3a2a5a',
                  'MX Glow': 7.0}},
       rig=('BN_STUDIO', {'world': '#000000', 'view': 'AgX', 'look': 'AgX - Punchy', 'exposure': -0.2,
                          'points': _tunnel_points(('#ff6ad8', 40.0), ('#5ad8ff', 260.0), ('#b46aff', 600.0)),
                          'bloom': 0.8, 'threshold': 0.6, 'vignette': 0.4, 'grain': 0.08}))
preset('BN_ONIONLOOP', 'Onion Loop', 'Bad Normals', 'MESH_ICOSPHERE',
       'His onion dome\'s harder shrink (0.35) tiled along a square corridor that climbs round a loop - up, over, '
       'down and back - a corner on every bar, the stepped spires growing with their bands, the kick rippling them '
       'out away from you',
       look='FRACTAL_TILES', env='VOID', palette='TOXIC',
       layers={'Shape': 2, 'Radius': 3.0, 'Around': 6, 'Rows': 40, 'Iterations': 3, 'Scale': 0.35, 'Offset': 0.9,
               'Speed (tiles per beat)': 1.0, 'Corners': 1.0, 'Turn Up': 1.0, 'Corner Every (beats)': 4.0,
               'Turn Beats': 1.0, 'Corner Radius': 7.0, 'Kick Push': 0.6},
       mat=FRACTAL_LILAC, rig=FRACTAL_LIGHTS)
# ---- Bad Normals: his hologram round corners (round 11 on Projector Hologram: "can we do some variations that
# utilize this effect with 90 degree turns we take in tunnels")
HOLO_RIG = ('BN_STUDIO', {'world': '#000000', 'view': 'Filmic', 'look': 'Medium Contrast', 'exposure': 0.0,
                          'bloom': 0.5, 'threshold': 0.8, 'vignette': 0.3, 'grain': 0.06})
preset('BN_HOLOCORNERS', 'Hologram Corners', 'Bad Normals', 'IMAGE_DATA',
       'His projector hologram as a corridor you fly down: frame after frame of his synthwave poster in slices of '
       'purple and pink light, its middle cut away, scan bands running down them, glitching and splitting red and '
       'blue on the snare, flickering on the kick - the corridor whipping round a sharp 90-degree corner on the first '
       'beat of every bar (any picture of yours: Your Picture)',
       look='HOLO_CORNERS', env='VOID', palette='STEEL', rig=HOLO_RIG)
preset('BN_HOLOLOOP', 'Hologram Loop', 'Bad Normals', 'IMAGE_DATA',
       'The hologram corridor climbing round a loop - up, over, down and back - a corner every two beats, the poster '
       'laid down it so every frame shows the next strip of it, faster, the scan bands racing on the kick (any '
       'picture of yours: Your Picture)',
       look='HOLO_CORNERS', env='VOID', palette='STEEL',
       layers={'Turn Up': 1.0, 'Corner Every (beats)': 2.0, 'Turn Beats': 0.5, 'Picture Roll': 1.0,
               'Speed (frames per beat)': 3.0, 'Scan Speed': 1.0},
       rig=HOLO_RIG)
# ---- MTR Animation: Flash Flight's thick storm cloud made into shapes (round 11 on Flash Flight: "bro this looks
# 20/10.... can we do some more cloud versions that sort of take this level of cloud thickness and do cool stuff with
# it like tunnels and tornados")
STORM_FLASHES = (('#d8e4ff', 25000.0, (-9.0, 18.0, 2.0), 'kick'), ('#d8e4ff', 25000.0, (9.0, 28.0, 3.0), 'snare'),
                 ('#d8e4ff', 18000.0, (0.0, 40.0, 10.0), 'kick'))
preset('MTR_STORMTUNNEL', 'Storm Tunnel', 'MTR Animation', 'LIGHT_SUN',
       'Flash Flight\'s storm bored into a tunnel: flying down a round channel through the thick cloud, its walls '
       'of dark boiling masses rolling round you as you go - every kick and snare lighting the wall from within '
       'somewhere ahead, flickering with the return strokes, then dark again',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       layers=dict(FLIGHT_LIGHT, **{'Flash (s)': 0.22, 'Hit Glow': 2.4, 'Rest': 0.6, 'Return Flash': 3.0,
                                    'Scatter Width': 12.0, 'Scatter Height': 1.0}),
       cam=FLIGHT_CAM,
       rig=('MTR_SHAFT', {'shaft': False, 'ground': False, 'dust': False, 'rim_W': 0.0, 'haze': 0.0,
                          'storm': dict(STORM_FLIGHT, bands=((-30.0, -24.0, 24.0, 30.0, 1.0),), coverage=0.62,
                                        density=1.5, warp=0.0, clear=(3.0, 5.5, 0.0, -0.6), clear_out=(11.0, 18.0),
                                        swirl=0.25, flow=3.0),
                          'moon_W': 0.6, 'moon_el': 35.0, 'moon_az': 160.0,
                          'strike_light': ('#d8e4ff', 60000.0, 3.0), 'vol': STORM_VOL, 'exposure': -0.2,
                          # (v38 build: the flashes in the tube, near its axis - out in the walls the thick cloud
                          # swallowed them - and three dim cold lights burning steadily down it, so between the
                          # flashes the tunnel glows faintly away into the dark instead of going black)
                          'flashes': (('#d8e4ff', 25000.0, (-4.0, 18.0, 1.0), 'kick'),
                                      ('#d8e4ff', 25000.0, (4.0, 28.0, 2.0), 'snare'),
                                      ('#d8e4ff', 18000.0, (0.0, 40.0, 3.0), 'kick'),
                                      ('#9aa8d0', 4000.0, (0.0, 10.0, 1.4), None),
                                      ('#9aa8d0', 8000.0, (0.0, 28.0, 1.4), None),
                                      ('#9aa8d0', 14000.0, (0.0, 55.0, 1.4), None)),
                          'flash_radius': 4.0}))
preset('MTR_TORNADO', 'Tornado', 'MTR Animation', 'FORCE_VORTEX',
       'Flash Flight\'s thick storm cloud wound into a tornado: a dark funnel twisting down out of the storm deck to '
       'the wet ground ahead of you, spinning round on the beat, faster near the ground - every kick and snare '
       'lightning flaring in the deck behind it, silhouetting the funnel, then dark again',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       # (v38 build: the strikes up in the deck - from under it they hung as balls of light over the ground - and
       # neither the moon nor the flashes mirrored in the wet ground as hard white discs)
       layers=dict(FLIGHT_LIGHT, **{'Flash (s)': 0.22, 'Hit Glow': 2.0, 'Rest': 0.4, 'Return Flash': 3.0,
                                    'Scatter Width': 40.0, 'Scatter Depth': 90.0, 'Scatter Height': 3.0,
                                    'Height': 19.0, 'Light At': 0.0}),
       cam={'mode': 3, 'radius': 10.0, 'height': 0.0, 'target_z': 1.6, 'lens': 24.0, 'drift': 0.3},
       rig=('MTR_SHAFT', {'shaft': False, 'ground': True, 'floor': -1.6, 'dust': False, 'rim_W': 0.0, 'haze': 0.0,
                          'storm': {'center': (0.0, 80.0, 12.0), 'size': (150.0, 150.0, 52.0),
                                    'bands': ((13.0, 16.0, 22.0, 26.0, 1.0),), 'coverage': 0.6, 'density': 1.5,
                                    'flow': 0.0, 'boil': 0.06, 'warp': 2.0, 'color': '#8a8f9c', 'anisotropy': 0.45,
                                    'vortex': {'at': (0.0, 0.0), 'z_bot': -13.5, 'z_top': 15.0, 'r_bot': 1.4,
                                               'r_top': 15.0, 'power': 2.6, 'wall': 3.2, 'spin': 0.9,
                                               'twist': 0.05, 'weight': 1.8}},
                          'sky_grad': {'stops': [(-1.0, '#060807'), (0.0, '#3a443f'), (0.12, '#283130'),
                                                 (1.0, '#101415')], 'sun_dir': None, 'ambient': 0.35},
                          'moon_W': 0.5, 'moon_el': 20.0, 'moon_az': 170.0, 'moon_spec': 0.0, 'flash_spec': 0.0,
                          'strike_light': ('#d8e4ff', 50000.0, 4.0), 'vol': STORM_VOL, 'exposure': -0.2,
                          'flashes': (('#dfe8ff', 60000.0, (-16.0, 95.0, 30.0), 'kick'),
                                      ('#dfe8ff', 50000.0, (18.0, 110.0, 32.0), 'snare'),
                                      ('#dfe8ff', 30000.0, (0.0, 70.0, 26.0), 'kick')),
                          'flash_radius': 6.0}))
preset('MTR_STORMEYE', 'Eye of the Storm', 'MTR Animation', 'FORCE_VORTEX',
       'In the eye of the storm: a wall of Flash Flight\'s thick cloud standing all round you and spinning on the '
       'beat, widening up into the deck overhead, the full moon high in the hole at the top - every kick and snare '
       'lightning flaring inside the eyewall, then dark again',
       look='CLOUD_LIGHT', env='VOID', palette='STEEL',
       layers=dict(FLIGHT_LIGHT, **{'Flash (s)': 0.22, 'Hit Glow': 2.0, 'Rest': 0.4, 'Return Flash': 3.0,
                                    'Scatter Width': 50.0, 'Scatter Depth': 30.0, 'Scatter Height': 14.0}),
       cam={'mode': 0, 'radius': 6.0, 'height': 1.0, 'target_z': 22.0, 'lens': 16.0, 'orbit_range': 360.0,
            'bars_per_orbit': 32.0, 'drift': 0.0},
       rig=('MTR_SHAFT', {'shaft': False, 'ground': True, 'floor': -1.6, 'dust': False, 'rim_W': 0.0, 'haze': 0.0,
                          'storm': {'center': (0.0, 0.0, 18.0), 'size': (130.0, 130.0, 46.0),
                                    'bands': ((16.0, 19.0, 22.0, 23.0, 0.6),), 'coverage': 0.6, 'density': 1.4,
                                    'flow': 0.0, 'boil': 0.06, 'warp': 2.0, 'color': '#8e94a6', 'anisotropy': 0.45,
                                    'vortex': {'at': (0.0, 0.0), 'z_bot': -19.0, 'z_top': 20.0, 'r_bot': 16.0,
                                               'r_top': 34.0, 'power': 1.8, 'wall': 10.0, 'spin': 0.35,
                                               'twist': 0.02, 'weight': 1.6, 'eye': True}},
                          # (v38 build: the full moon high in the hole at the top, its cold light down the
                          # eyewall - with the sky there black the eye read as a black ball)
                          'sky_grad': {'stops': [(-1.0, '#040506'), (0.0, '#1c2230'), (0.3, '#121d36'),
                                                 (1.0, '#17284a')], 'sun_color': '#e8eeff', 'sun_size': 1.4,
                                       'sun_strength': 14.0, 'halo': 0.3, 'ambient': 0.2},
                          'sun_W': 1.4, 'sun_color': '#a9bcff', 'sun_el': 74.0, 'sun_az': 0.0, 'sun_angle': 0.6,
                          'sun_ch': None, 'flash_spec': 0.0,
                          'strike_light': ('#d8e4ff', 50000.0, 4.0), 'vol': STORM_VOL, 'exposure': -0.2,
                          'flashes': (('#dfe8ff', 60000.0, (-22.0, 8.0, 14.0), 'kick'),
                                      ('#dfe8ff', 50000.0, (20.0, -12.0, 18.0), 'snare'),
                                      ('#dfe8ff', 40000.0, (4.0, 24.0, 24.0), 'kick')),
                          'flash_radius': 6.0}))
# ---- the clouds on the blue CRT (round 11 on Memory on CRT: "can u add this effect onto the clouds")
_again('MTR_CLOUDMOONCRT', 'MTR_CLOUDMOON', 'Moonlit Clouds CRT',
       'The moonlit flight on an old blue CRT: the cloud masses in muted phosphor blue, scan lines across the curved '
       'glass, the cold glow welling up inside them on the kick', vfx='CRT_BLUE')
_again('MTR_STORMCRT', 'MTR_STORMFLASH', 'Flash Flight CRT',
       'Flash Flight on an old blue CRT: the storm in muted phosphor blue, scan lines across the curved glass, every '
       'kick and snare lighting the cloud from within and flaring the tube', vfx='CRT_BLUE')
# ---- Cinematic Cookie
_again('CC_WIREPANOCRT', 'CC_WIREPANO', 'Wire Panorama CRT',
       'His wire panorama in the blue CRT (round 11: "this is sick, can we do a variation in the crt blue"): the tube '
       'of turbulent wires through the 360-degree lens in muted phosphor blue, scan lines across the curved glass, '
       'the turns surging on every kick', vfx='CRT_BLUE')
preset('CC_MEMORYSCAN', 'Memory Scan', 'Cinematic Cookie', 'OUTLINER_OB_POINTCLOUD',
       'Taped Memory and Point Cloud Scan in one (round 11: "any chance u can merge this with the point cloud one?"): '
       'the bust as ninety thousand dots of its own colour, flung into drifting streaks on the bass, standing in '
       'front of the memory photo pulled apart into hanging streaks behind it - both on the old camcorder tape, the '
       'tracking tearing through on the snare (any picture or model of yours: Your Picture, Your Object)',
       look='POINT_SCAN', plus=['MEMORY_SMEAR'], env='VOID', palette='STEEL',
       layers={'Point Scan': {'Dot Size': 0.0016, 'Points': 90000},
               'Memory Smear': {'Snare Dissolve': 0.45, 'Near': 3.0, 'Far': 5.5, 'Photo Flash': 0.2}},
       place={'Memory Smear': {'loc': (0.0, -1.5, 0.42)}},
       rig=('CC_TWOTONE', dict(CC_FILM, world='#0b1422', haze=0.25, haze_color='#a9c4ff',
                               haze_center=(0.0, 0.0, 0.2), haze_size=(3.0, 3.0, 2.0), anisotropy=0.3,
                               lights=({'name': 'Lamp', 'color': '#c8d9ff', 'W': 60.0, 'at': (0.6, -0.8, 1.2),
                                        'ch': 'kick', 'rest': 0.9, 'react': 0.2, 'radius': 0.4},),
                               exposure=-0.2, glare='Bloom', bloom=0.3, threshold=0.9, size=0.6, vignette=0.4,
                               grain=0.05)),
       vfx='WOLFS_TAPE')
# ---- wo1fs: a pair of eyes (round 11 on Bloodshot Raw: "looking sick, can u do something with 2 eyes for a version")
_again('WF_EYEPAIR', 'WF_EYEBLOODRAW', 'Bloodshot Pair',
       'Bloodshot Raw twice over: two brown eyes side by side in their red cut, their veins real vessels running in '
       'toward the irises, looking round together in jumps on the beat, turned in a little toward each other, the '
       'pupils opening with the hits, the frame strobing down on the kick',
       layers={'Fibres': 1, 'Fibre Width': 0.0002, 'Kick Open': 0.3, 'Bass Open': 0.12, 'Eyes': 2, 'Eye Gap': 2.6,
               'Cross': 0.06},
       cam={'radius': 11.0, 'lens': 50.0})
# ---- the Instant Dither on the presets rated highest across the rounds (Krysidian's Instant Dither, the user's
# instant-dither skill; round 11 on Taped Memory: "can u use the dither effect on a batch")
for _k, _base, _lab, _vfx, _d in (
        ('MTR_STORMDITHER', 'MTR_STORMFLASH', 'Flash Flight Dither', 'IDITHER_ICE',
         'Flash Flight (20/10) through the Instant Dither: the storm in one icy blue, dithered between five levels in '
         '3-pixel blocks, every flash inside the cloud swelling the pixels'),
        ('MTR_CLOUDMOONDITHER', 'MTR_CLOUDMOON', 'Moonlit Dither', 'IDITHER_MONO',
         'Moonlit Clouds through the Instant Dither: the night flight in three greys, a one-bit screen with a grey '
         'between, the moon\'s halo in Bayer dots'),
        ('CC_WIREPANODITHER', 'CC_WIREPANO', 'Wire Panorama Dither', 'IDITHER_AMBER',
         'Wire Panorama through the Instant Dither: the tube of wires in one warm amber, dithered between five levels '
         'like an old terminal, the pixels doubling on the kick'),
        ('CC_SMEARDITHER', 'CC_SMEARTAPE', 'Dithered Memory', 'IDITHER_TAPE',
         'Taped Memory through the Instant Dither: the camcorder tape\'s wobble and tearing cut into 3-pixel blocks '
         'of four levels a channel'),
        ('WF_EYEDITHER', 'WF_EYEBLOODRAW', 'Bloodshot Dither', 'IDITHER_BLOOD',
         'Bloodshot Raw through the Instant Dither: the eye in one blood red, dithered between four levels in '
         '4-pixel blocks, the pixels doubling on the kick'),
        ('DK_ISOTUNNELDITHER', 'DK_ISOTUNNEL', 'Isoline Tunnel Dither', 'IDITHER_GREENS',
         'Isoline Tunnel (11/10) through the Instant Dither: the tunnel in a handheld\'s four greens, dithered '
         'between them in 4-pixel blocks'),
        ('DK_HYPERSTORMDITHER', 'DK_HYPERSTORM', 'Hyperspace Dither', 'IDITHER_CHUNKY',
         'Hyperspace Storm (11/10) through the Instant Dither: chunky 7-pixel blocks, three levels a channel, the '
         'blocks swelling on the kick'),
        ('DK_ISOCANYONDITHER', 'DK_ISOCANYON', 'Isoline Canyon Dither', 'IDITHER',
         'Isoline Canyon through the Instant Dither: the canyon in 3-pixel blocks, every channel cut to four levels '
         'with a Bayer dither between them, the pixels doubling on the kick'),
        ('DK_RINGCORNERSDITHER', 'DK_RINGCORNERS', 'Ring Corners Dither', 'IDITHER_PALETTE',
         'Ring Corners (the gold standard) through the Instant Dither\'s own palette: the rings in orange-red, lime '
         'and purple, four levels a channel, round every corner'),
        ('DK_LATTICEDITHER', 'DK_LATTICETWIST', 'Lattice Twist Dither', 'IDITHER_MONO',
         'Lattice Twist through the Instant Dither: the twisting lattice in three greys, a one-bit screen with a grey '
         'between'),
        ('DK_BLOOMDITHER', 'DK_BLOOM', 'Core Bloom Dither', 'IDITHER_8',
         'Core Bloom through the Instant Dither: the hard eight colours, two levels a channel, every tone between '
         'them dither'),
        ('IM_CORONABURSTDITHER', 'IM_CORONABURST', 'Corona Burst Dither', 'IDITHER_ICE',
         'Corona Burst through the Instant Dither: the corona in one icy blue, dithered between five levels in '
         '3-pixel blocks')):
    _again(_k, _base, _lab, _d, vfx=_vfx)


# ==================================================================================================== v39
# FX Playlist Presets 1.15 (another Claude's rebuilds of YouTube VFX tutorials): its 85 audio-reactive presets, each
# whole as it was made - its own camera, world, light, grade and glow - with its FX Drive played by the song
# (viz/fxplaylist.py; the values: engine/fxdrive.py). The Void set, no Look, the 'FXP' rig.
from .viz import fxplaylist as _fxp  # noqa: E402
_fxp.register_presets(preset)


# ==================================================================================================== v42
# Fusion Mixes (round 14: "can u make a new batch of presets that mixes some of the new techniques with our old
# presets?"): the favourites with a Fusion's world inside them (viz/fxp_fuse.py), and three Fusions through the old
# presets' Visual FX.
from .viz import fxp_fuse as _fuse  # noqa: E402
_fuse.register_presets(preset)


# ==================================================================================================== v43
# Fusion Blends (round 15, on the Fusion Mixes: "not my favorite batch as it really is just 2 of the different ones
# layered on top of each other. instead can u try to blend the techniques learned from the 2 rather than just doing
# the 2 over the top of each other?"): each one scene, made the way the Fusions were - a favourite's motion with a new
# look - the favourite's structure, flight and music drawn the way one of the Fusions draws (viz/looks_v43.py,
# viz/surfaces_v43.py).
BLEND = 'Fusion Blends'
preset('BL_LEADEDCORNERS', 'Leaded Corners', BLEND, 'MOD_LATTICE',
       'Ring Corners drawn as Leadlight: the solid tunnel whipping round a sharp 90-degree corner on the first beat of '
       'every bar, its wall a leaded stained-glass window - a rosette in every pane, held in lead - lit from behind '
       'by the music, every kick and snare a blaze racing away down the glass',
       look='LEADED_CORNERS', env='VOID', palette='STEEL', rig=RING_RIG, kind='TUNNELS', blend_of=('DK_RINGCORNERS',
                                                                                                'fu_leadlight'))
preset('BL_DAMASKCORNERS', 'Damask Corners', BLEND, 'MOD_SMOOTH',
       'Ring Corners drawn as Jacquard: the tunnel round its four corners woven as a damask, each ring a pass of the '
       'weft and its spectrum the punched card - the song woven into the cloth as it recedes, the hits a sheen racing '
       'away along the threads',
       look='DAMASK_CORNERS', env='VOID', palette='STEEL', rig=RING_RIG, kind='TUNNELS', blend_of=('DK_RINGCORNERS',
                                                                                                'fu_jacquard'))
preset('BL_CLOISONNEHUD', 'Cloisonne HUD', BLEND, 'MESH_GRID',
       'HUD Tunnel Open drawn as Cloisonne: flown through wall after wall with a round hole in each, every wall gold '
       'wires and enamel - the grid lines gold, rings, squares and quarters bent in the cells, the enamel glowing with '
       'its band - every hit lighting the wall at the front and racing away down the walls',
       look='CLOISONNE_HUD', env='VOID', palette='GOLD', kind='HUDS', blend_of=('DK_HUDOPEN', 'fu_cloisonne'),
       rig=('DK_TUNNEL', {'lens_W': 120.0, 'lens_color': '#fff1d8', 'ahead_W': 400.0, 'ahead_at': 8.0,
                          'ahead_color': '#ffd9a0', 'far_W': 0.0, 'haze': 0.006, 'haze_center': (0.0, 40.0, 0.4),
                          'haze_size': (30.0, 90.0, 20.0), 'look': 'AgX - Medium High Contrast', 'bloom': 0.45,
                          'threshold': 0.85, 'exposure': 0.0}))
preset('BL_MAKIECANYON', 'Maki-e Canyon', BLEND, 'IPO_EASE_IN_OUT',
       'Isoline Canyon drawn as Lacquer: flown fast and low down the deep canyon in black lacquer, its contour lines '
       'laid in gold dust thick along each line and thinning between, flakes flashing on the hits, red lacquer on '
       'the heights, the whole canyon jumping on the kick',
       look='MAKIE_CANYON', env='VOID', palette='GOLD', kind='TERRAIN', blend_of=('DK_ISOCANYON', 'fu_lacquer'),
       rig=('DK_SUN', {'sun': 2.5, 'direction': (-3.0, 8.0, -3.5), 'exposure': 0.2, 'bloom': 0.35}))
preset('BL_FILMWISP', 'Film Wisp', BLEND, 'STROKE',
       'Data Wisp drawn as Membrane: the bloom of hair-fine fibres drifting in its current, every fibre a strand of '
       'soap film coloured by thin-film interference, the film as thick as its band is loud, every hit a wave out '
       'along the strands',
       look='FILM_WISP', env='VOID', palette='STEEL', kind='CORES', blend_of=('DK_DATAWISP', 'fu_membrane'),
       rig=('DK_CORE', {'color': '#dff1ff', 'core_W': 700.0, 'haze': 0.035}))
preset('BL_PAPERCANYON', 'Paper Canyon', BLEND, 'IMAGE_RGB',
       'Isoline Canyon drawn as Papercut: flown fast and low down the canyon laid out as a stack of coloured paper '
       'sheets cut along its contours, each throwing a soft shadow on the next; the walls rising with the lows re-cut '
       'the sheets as they come, the cut edges glowing with the music, the canyon jumping on the kick',
       look='PAPER_CANYON', env='VOID', palette='EMBER', kind='TERRAIN', blend_of=('DK_ISOCANYON', 'fu_papercut'),
       rig=('DK_SUN', {'sun': 4.0, 'sun_color': '#fff1dc', 'direction': (-0.75, 0.35, -0.55), 'angle': 6.0,
                       'exposure': 0.0, 'bloom': 0.2}))
preset('BL_HOPFCORONA', 'Hopf Corona', BLEND, 'LIGHT_SUN',
       'Corona Burst drawn on Halo\'s world: its hair-fine wisps thrown hard on every kick round the Hopf fibration - '
       'linked circles lying on nested tori, each torus a band - the loud bands fastest, in gold and white, the whole '
       'fibration turning slowly through the fourth direction',
       look='HOPF_CORONA', env='VOID', palette='GOLD', kind='RINGS', blend_of=('IM_CORONABURST', 'fu_halo'),
       rig=('IM_GLOW', {'side': ((0.010, 0.006, 0.002), -1)}))
preset('BL_GUILLOCHECORE', 'Guilloche Core', BLEND, 'PROP_CON',
       'Core Ring drawn as Guilloche: the CPU mandala laid on an engine-turned dial under violet enamel, the camera '
       'orbiting it a turn every 8 bars; every kick flashes the core and its ripple runs out through the wires and the '
       'enamel together, bands of shine turning across the dial',
       look='GUILLOCHE_CORE', env='VOID', palette='GOLD', kind='RINGS', blend_of=('DK_CORERING', 'fu_guilloche'),
       rig=('DK_POOLS', {'layout': 'ring', 'power': 0.35}))
# (v44, round 16 on it: "no turns make grey texture transparent" - straight, its tiles' white ground see-through:
# Azulejo Tunnel, the key kept so files and marks still find it)
preset('BL_AZULEJOCORNERS', 'Azulejo Tunnel', BLEND, 'MESH_GRID',
       'Ring Corners drawn as Azulejo, straight: the tunnel lined with three walls of cobalt pattern tiles whose white '
       'ground is see-through, so each wall\'s painting floats over the ones behind it; every hit a burn racing away '
       'down it that takes the inner tiles away, the tiles growing back after it, the painting glowing with its band',
       look='AZULEJO_CORNERS', env='VOID', palette='STEEL', kind='TUNNELS', blend_of=('DK_RINGCORNERS', 'fu_azulejo'),
       rig=('DK_TUNNEL', {'lens_W': 60.0, 'lens_color': '#e8efff', 'ahead_W': 300.0, 'ahead_at': 7.0,
                          'ahead_color': '#ffe2c0', 'far_W': 0.0, 'haze': 0.0, 'look': 'AgX - Punchy', 'bloom': 0.5,
                          'threshold': 0.7}))
preset('BL_NAUTILUSRINGS', 'Nautilus Rings', BLEND, 'FORCE_VORTEX',
       'Nautilus drawn as the Ring Tunnel: the tunnel of hairline rings coiled into a logarithmic spiral, every turn '
       'half the size, flown down for ever toward a light it never reaches; each ring a moment of the song, every hit '
       'a bright ring racing away round the coil',
       look='NAUTILUS_RINGS', env='VOID', palette='STEEL', rig=RING_RIG, kind='TUNNELS',
       blend_of=('DK_RINGRUSH', 'fu_nautilus'))


# ==================================================================================================== v44
# Round 16 ("great work, can u work on the edits and do another batch of new unique audio reactive presets"): the
# Fusion Blends the user marked - Azulejo Corners straight and see-through (Azulejo Tunnel, above), Damask Corners
# without its turns, Maki-e Canyon with turns - and the Song Machines: each reads a part of the music no preset drew
# before (viz/looks_v44.py, viz/groups_v44.py, viz/surfaces_v44.py, their rooms in viz/rigs_list.py).
preset('BL_DAMASKTUNNEL', 'Damask Tunnel', BLEND, 'MOD_SMOOTH',
       'Damask Corners without its turns ("can we do a version without turns"): the solid tunnel straight ahead woven '
       'as a damask, each ring a pass of the weft and its spectrum the punched card - the song woven into the cloth '
       'as it recedes, the hits a sheen racing away along the threads',
       look='DAMASK_TUNNEL', env='VOID', palette='STEEL', rig=RING_RIG, kind='TUNNELS',
       blend_of=('DK_RINGCORNERS', 'fu_jacquard'))
preset('BL_MAKIECORNERS', 'Maki-e Corners', BLEND, 'IPO_EASE_IN_OUT',
       'Maki-e Canyon with Ring Corners\' turns ("can we make a version like this that has turns?"): flown fast and '
       'low down the canyon in black lacquer, its contour lines laid in gold dust, and every two bars, on the beat, '
       'the canyon whipping round a sharp 90-degree corner, the gold walls swinging across as you take it',
       look='MAKIE_CORNERS', env='VOID', palette='GOLD', kind='TERRAIN', blend_of=('DK_ISOCANYON', 'fu_lacquer'),
       rig=('DK_SUN', {'sun': 2.5, 'direction': (-3.0, 8.0, -3.5), 'exposure': 0.2, 'bloom': 0.35}))
SONG = 'Song Machines'
preset('SM_STEPCITY', 'Step City', SONG, 'HOME',
       'The drum pattern as a city: a building for every sixteenth of every bar on either side of the street, a row '
       'each for the kick, the snare and the hats, as tall as the hit on its step - the skyline is the beat - flown '
       'down at a bar every ten metres, the bars to come standing ahead, each step flashing as it plays under you',
       look='STEP_CITY', env='VOID', palette='STEEL', kind='TERRAIN', rig='SM_STREET')
# (v45, round 17: Tempo Orrery dropped on the Song Machines page - its Look, kind and room stay for the files that
# use them)
preset('SM_STEMRANGES', 'Stem Ranges', SONG, 'IPO_EASE_IN_OUT',
       'Isoline Canyon split into four ranges side by side, one for each stem - the drums, the bass, the vocals and '
       'the rest - each drawn in its own colour and rising with its own stem: the vocals\' range rises when the singer '
       'comes in and sinks when they stop',
       look='STEM_RANGES', env='VOID', palette='STEEL', kind='TERRAIN', rig='SM_VALLEY')
preset('SM_SUMINAGASHI', 'Suminagashi', SONG, 'MOD_OCEAN',
       'Floating ink, the music dropping it: the kick, the snare, the hats and the vocals each touch ink to still '
       'dark water at their own point, every hit a ring spreading at the speed of the water, so the basin holds the '
       'last seconds of the song as nested rings, marbled by the swirl and pulled into lobes by the kick',
       look='SUMINAGASHI', env='VOID', palette='STEEL', kind='RINGS', rig='SM_POOL')
preset('SM_STEREOWINGS', 'Stereo Wings', SONG, 'MOD_PHYSICS',
       'The stereo field as leaded glass wings: spread flat toward you when the sound is wide, folded back to a '
       'sliver when it goes mono, beating on the kick, each pane lit by its band and the light behind them as bright '
       'as the sound is bright',
       look='STEREO_WINGS', env='VOID', palette='STEEL', kind='CORES', rig='SM_LIGHTBOX')

# ==================================================================================================== v45
# Round 17 ("can u continue building out new presets"): Tempo Orrery dropped (above), five more Song Machines - each
# reading a part of the music no preset drew before - and a variant of each of the four kept (viz/looks_v45.py,
# viz/groups_v45.py, viz/surfaces_v45.py, their rooms in viz/rigs_list.py; Step City's Corners in groups_v44.py).
preset('SM_FERROBASS', 'Ferro Bass', SONG, 'FORCE_MAGNETIC',
       'Ferrofluid over a magnet, the bass the magnet: black spikes standing up in a hexagonal lattice when the bass '
       'plays, each ring on its own band of the bass (the low notes in the middle, the higher toward the rim) so the '
       'bassline moves them in and out, every kick a ripple running out across the pool, strip lights down every spike',
       look='FERRO_BASS', env='VOID', palette='STEEL', kind='SCENES', rig='SM_STRIPS')
preset('SM_STEMRIVER', 'Stem River', SONG, 'MOD_WAVE',
       'The stems\' share of the mix as a river flown over - a 3D streamgraph: the vocals, the drums, the bass and the '
       'rest side by side, each band as wide as its share of the sound and as high as it is loud, its spectrum running '
       'along it in ridges, a stem\'s band narrowing away when it stops, every kick a bar of light across the river',
       look='STEM_RIVER', env='VOID', palette='STEEL', kind='TERRAIN', rig='SM_RIVERNIGHT')
# (v46, round 18: Voice Brush dropped on the Song Machines 2 page - its Look, kind, the Voice Brush visualizer and its
# room, Scroll Room, stay for the files that use them)
preset('SM_SOUNDKNOTS', 'Sound Knots', SONG, 'FORCE_HARMONIC',
       'Each stem\'s waveform as its phase portrait - the curve through (w(t), w(t - d), w(t - 2d)) - four knots of '
       'light in the stems\' colours: a held note a closed loop, a chord a knot, the hats a ball of yarn, the beam '
       'brightest where it lingers as a scope\'s, its last frames trailing',
       look='SOUND_KNOTS', env='VOID', palette='STEEL', kind='WAVEFORMS', rig='SM_BLACKBOX')
preset('SM_KICKSUNFLOWER', 'Kick Sunflower', SONG, 'LIGHT_SUN',
       'Every kick of the song so far as a floret of a sunflower: kick n at the golden angle round and sqrt(n / all '
       'the song\'s kicks) of the way out, so the head grows to full size as the song ends, each floret as big as its '
       'kick was hard and coloured by its section - the song\'s form in rings - the newest flashing as it lands',
       look='KICK_SUNFLOWER', env='VOID', palette='GOLD', kind='RINGS', rig='SM_GARDEN')
# (v46, round 18: Step City Corners dropped - its Look and Step City's Corners option stay for the files that use them)
preset('SM_SUMIPAPER', 'Suminagashi Paper', SONG, 'MOD_OCEAN',
       'Suminagashi the classic way: black sumi ink on pale water, matt as the paper it is printed on - every hit of '
       'the kick, snare, hats and vocals a black ring spreading at the speed of the water, the hats\' fine as a '
       'fingerprint, the snare\'s indigo, marbled by the swirl and pulled into lobes by the kick',
       look='SUMI_PAPER', env='VOID', palette='STEEL', kind='RINGS',
       rig=('SM_POOL', {'lamp_W': 700.0, 'window_W': 260.0, 'reflect': '#1a1814', 'bloom': 0.1, 'threshold': 1.2,
                        'exposure': -0.2}))
preset('SM_MORPHOWINGS', 'Morpho Wings', SONG, 'MOD_PHYSICS',
       'Stereo Wings in a morpho butterfly\'s blue: spreading as wide as the sound, folding to a sliver when it goes '
       'mono, beating on the kick - their colour made of light, deep blue face-on, violet as they fold away and '
       'toward cyan where their band plays loud, fine dark veins, black margins with white spots',
       look='MORPHO_WINGS', env='VOID', palette='STEEL', kind='CORES',
       rig=('SM_LIGHTBOX', {'back_color': '#bcd2ff', 'back_W': 1800.0, 'key_W': 420.0}))
preset('SM_STEMTUNNEL', 'Stem Tunnel', SONG, 'MOD_CURVE',
       'Stem Ranges curled into a tunnel round you: the drums, the bass, the vocals and the rest each a quarter of the '
       'round in contour lines of its own colour, reaching in toward you as its stem plays and spiralling past as the '
       'tunnel twists - the vocals\' quarter closing in when the singer comes in',
       look='STEM_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS', rig='SM_VALLEY')

# ==================================================================================================== v46
# Round 18 ("can u continue making new presets"): Voice Brush and Step City Corners dropped (above), Stem River made
# more audio reactive ("can this be more audio reactive": its Reaction), four more Song Machines - each a thing the
# music plays - and a variant of each of the six kept (viz/looks_v46.py, viz/groups_v46.py, viz/surfaces_v46.py,
# their rooms in viz/rigs_list.py).
# (v47, round 19: Chladni Plate and Tesla Coil dropped on the Song Machines 3 page - their Looks, kinds, visualizers
# and rooms, Plate Lab and Tesla Lab, stay for the files that use them)
preset('SM_EVENTHORIZON', 'Accretion Disc', SONG, 'SHADING_RENDERED',
       'A black hole whose accretion disc is the song\'s spectrum: each band a ring of hot gas, the lows close in, as '
       'bright as its band and orbiting as Kepler has it, the side coming toward you brighter; the far side bent into '
       'a halo round the shadow, every kick a flare running out through the disc, the stars twinkling with the hats',
       look='EVENT_HORIZON', env='VOID', palette='STEEL', kind='RINGS', rig=('SM_BLACKBOX', {'bloom': 0.65}))
preset('SM_KINETICRAIN', 'Kinetic Rain', SONG, 'MOD_INSTANCE',
       'A kinetic sculpture the music moves: hundreds of polished copper drops hung on fine wires, each raised and '
       'lowered by its winch into one flowing surface - each ring of drops on its own band of the spectrum, every '
       'kick a wave running out across them, the snare a turning swirl, the voice lifting the middle',
       look='KINETIC_RAIN', env='VOID', palette='STEEL', kind='SCENES', rig='SM_GALLERY')
preset('SM_WAVETUNNEL', 'Wave Tunnel', SONG, 'MOD_WAVE',
       'Stem Tunnel flown through the stems\' sound waves themselves: rings coming at you, each a moment of the song, '
       'each quarter of a ring one stem\'s waveform wrapped round the tunnel - a kick a swell reaching in, a held note '
       'a ripple, the hats a fuzz - every ring flaring as it passes now, spiralling past as the tunnel twists',
       look='WAVE_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS', rig='SM_BLACKBOX')
preset('SM_LASERKNOTS', 'Laser Knots', SONG, 'LIGHT_SPOT',
       'Sound Knots as a laser show: each stem\'s waveform drawn as its phase portrait by a fan of beams from its own '
       'projector across a dark, hazy room onto a screen - a held note a loop, a chord a knot, the hats a scribble - '
       'the fans sweeping on the bars and strobing on their stem\'s hits',
       look='LASER_KNOTS', env='VOID', palette='STEEL', kind='WAVEFORMS', rig='SM_BLACKBOX')
preset('SM_FERROSPHERE', 'Ferro Sphere', SONG, 'SHADING_SOLID',
       'Ferro Bass on a ball, as ferrofluid sculptures are: a black liquid sphere over its magnet, spikes standing up '
       'all over it with the bass, each belt round it on its own band (the low notes at the top), every kick a ripple '
       'running down from the top, the strip lights running down every spike',
       look='FERRO_SPHERE', env='VOID', palette='STEEL', kind='CORES', rig='SM_STRIPS')
# (v47, round 19: Hit Galaxy dropped - its Look, kind and the Galaxy visualizer stay for the files that use it)
preset('SM_GLASSWING', 'Glasswing', SONG, 'MOD_PHYSICS',
       'Stereo Wings as a glasswing butterfly\'s: clear glass wings spreading as wide as the sound, folding to a '
       'sliver when it goes mono, beating on the kick - the light box shining through the panes, the dark veins '
       'glowing amber as their band plays, dark margins with an orange band at the tips',
       look='GLASSWING', env='VOID', palette='STEEL', kind='CORES',
       rig=('SM_LIGHTBOX', {'back_color': '#fff1e0', 'back_W': 4200.0, 'key_W': 380.0, 'haze': 0.06}))
preset('SM_GOLDINK', 'Gold Ink', SONG, 'MOD_OCEAN',
       'Suminagashi in gold: gold, silver and copper leaf floating on black lacquer water - every hit of the kick, '
       'snare, hats and vocals a ring of metal spreading at the speed of the water, the rings catching the lamp, '
       'marbled by the swirl and pulled into lobes by the kick',
       look='GOLD_INK', env='VOID', palette='GOLD', kind='RINGS',
       rig=('SM_POOL', {'lamp_W': 1100.0, 'window_W': 420.0, 'reflect': '#14110c', 'bloom': 0.25,
                        'threshold': 1.0}))

# ==================================================================================================== v47
# Round 19 ("can u continue building out new unique audio reactive presets"): Chladni Plate, Tesla Coil and Hit Galaxy
# dropped (above), the Accretion Disc's jets taken off ("can u remove the blue thing going in center top bottom"),
# four Song Machines locked to the beat grid, and two beat variants each of Laser Knots and Ferro Sphere ("can we try
# to make some more variants that are more synced to the beat") - viz/looks_v47.py, viz/groups_v47.py,
# viz/surfaces_v47.py, the Beat panels in viz/groups_v46.py, the rooms Machine Hall and Backline in viz/rigs_list.py.
# (v48, round 20: Pipe Dream and Speaker Wall dropped on the Song Machines 4 page - their Looks, kinds, visualizers
# and rooms, Machine Hall and Backline, stay for the files that use them)
# (v48, round 20: Pendulum Wave hung level from out of shot in the Void, flashing and pushed on the beat; Beat Cube's
# turns snapping from the beat)
preset('SM_PENDULUMWAVE', 'Pendulum Wave', SONG, 'PHYSICS',
       'A pendulum wave locked to the song\'s phrases, hanging in the dark: sixteen glowing bobs in a level row on '
       'strings running up out of sight, each making one swing more every eight bars than the one before, drifting '
       'out of step into travelling waves and snakes and lining up again on the phrase\'s downbeat - every beat a '
       'flash through the row, the bobs passing the bottom on it flaring, the swing pushed on each beat',
       look='PENDULUM_WAVE', env='VOID', palette='STEEL', kind='SCENES', rig='SM_VOID')
preset('SM_BEATCUBE', 'Beat Cube', SONG, 'MESH_CUBE',
       'A cube puzzle that plays the beat: a slice snaps round a quarter from every beat - four moves scramble it, '
       'the same four undone in reverse solve it, so it comes back whole every other bar and flashes - its stickers '
       'lit from within by the band of the height they are at, flashing as each turn starts, parting on the kick',
       look='BEAT_CUBE', env='VOID', palette='STEEL', kind='CORES', rig='SM_STRIPS')
preset('SM_BEATLASERS', 'Beat Lasers', SONG, 'LIGHT_SPOT',
       'Laser Knots locked to the beat: each projector\'s fan of beams jumping to a new angle on every beat and '
       'flashing on it, fading before the next, the four projectors chasing through the bar a beat each, the '
       'downbeat brightest - each figure still its stem\'s waveform drawn as a knot',
       look='BEAT_LASERS', env='VOID', palette='STEEL', kind='WAVEFORMS', rig='SM_BLACKBOX')
preset('SM_KNOTTURNS', 'Knot Turns', SONG, 'LIGHT_SPOT',
       'Laser Knots turning on the beat: the four stems\' knots of light turning a quarter on every beat, eased onto '
       'it, two one way and two the other, the fans of beams swinging round with them, every beat a flash',
       look='KNOT_TURNS', env='VOID', palette='STEEL', kind='WAVEFORMS', rig='SM_BLACKBOX')
preset('SM_PULSESPHERE', 'Pulse Sphere', SONG, 'SHADING_SOLID',
       'Ferro Sphere pumping on the beat: every spike on the ball standing up on every beat and melting back before '
       'the next, the downbeat tallest, the bassline\'s belts of spikes rising over it, the ball snapping round a '
       'sixteenth of a turn each beat under the strip lights',
       look='PULSE_SPHERE', env='VOID', palette='STEEL', kind='CORES', rig='SM_STRIPS')
preset('SM_CLOCKSPHERE', 'Clock Sphere', SONG, 'SHADING_SOLID',
       'Ferro Sphere keeping time: a hand of spikes standing up pole to pole and stepping round the ball once a bar, '
       'a step every sixteenth note, its spikes falling back behind it, over the bassline\'s belts of spikes and '
       'every kick\'s ripple',
       look='CLOCK_SPHERE', env='VOID', palette='STEEL', kind='CORES',
       rig=('SM_STRIPS', {'kick_color': '#36c8ff', 'snare_color': '#ff5ab0'}))

# ==================================================================================================== v48
# Round 20 ("can u continue building out new color correction type presets and make changes to new audio reactive
# presets + a batch of new unique ones"): Pipe Dream and Speaker Wall dropped and Pendulum Wave and Beat Cube changed
# (above), and five more Song Machines, every move starting on the beat, on dark grounds - viz/looks_v48.py,
# viz/groups_v48.py, viz/surfaces_v48.py, the rooms Display Hall and Tank Room in viz/rigs_list.py.
preset('SM_FLIPWALL', 'Flip Dots', SONG, 'MESH_GRID',
       'A flip-disc board flipping between patterns of the song, a new one every four bars: an EQ stepping on the '
       '16ths, a ring from the middle on every kick, the beat counted in big digits, a wipe across the board on every '
       'beat, a rippling checker, a pinwheel stepping round - each change clattering across the board, the discs '
       'overshooting and settling, glinting as they turn, under a raking light',
       look='FLIP_WALL', env='VOID', palette='STEEL', kind='HUDS', rig='SM_DISPLAY')
preset('SM_RIPPLETANK', 'Ripple Tank', SONG, 'MOD_WAVE',
       'A ripple tank in the dark: every kick a drop falling into the middle to land on the beat, every snare one to '
       'the left or right, the hats a scatter - the rings spreading and crossing each other and the bass\'s waves from '
       'two dippers at the back, the crests lit in their drum\'s colour, three strip lights mirrored in the water',
       look='RIPPLE_TANK', env='VOID', palette='STEEL', kind='RINGS', rig='SM_TANK')
preset('SM_HARMONOGRAPH', 'Harmonograph', SONG, 'CURVE_NCURVE',
       'A harmonograph drawing in light: a decaying figure of two pendulums\' swings drawn over four bars, its loops '
       'on the beat, each beat\'s stretch of line brighter with a bead on it, the line as bright as the song was loud '
       'when it was drawn - a new figure on every fourth downbeat, the last fading behind it',
       look='HARMONOGRAPH', env='VOID', palette='STEEL', kind='LINES', rig='SM_BLACKBOX')
# (v50, round 22: "can u just have the camera lens' no back covering and no glow" - the lenses alone, no faceplate,
# no light behind, nothing glowing)
preset('SM_IRISWALL', 'Iris Wall', SONG, 'CAMERA_DATA',
       'A wall of camera lenses floating in the dark, nothing behind them and nothing glowing: every iris as open as '
       'its band of the spectrum, snapping to it on every 16th, its curved blades stepping round on every beat, all '
       'of them blinking shut on the downbeat, the f-stop marks turning as they open',
       look='IRIS_WALL', env='VOID', palette='STEEL', kind='SCENES', rig=('SM_VOID', {'key_W': 1700.0}))
preset('SM_GIMBAL', 'Gimbal', SONG, 'ORIENTATION_GIMBAL',
       'A gimbal counting the beats in binary: five rings inside each other on pins, the innermost turning a quarter '
       'from every beat, each ring out half as often - the outermost every four bars - their LEDs filling round with '
       'their bands, each flashing as it turns, a core pulsing on the kick, under the strip lights',
       look='GIMBAL', env='VOID', palette='STEEL', kind='RINGS', rig='SM_STRIPS')

# ==================================================================================================== v49
# Round 21 ("can u do another batch just like last round?"): five more Song Machines on the song's grid, on dark
# grounds, and two Harmonographs with the reset on the downbeat ("could u try some where the timing is more on beat for
# the reset") - viz/looks_v49.py, viz/groups_v49.py, viz/surfaces_v49.py, the rooms Factory Floor and Night Beach in
# viz/rigs_list.py.
# (v50, round 22: Clockwork and Strandbeest dropped on the Song Machines 6 page - their Looks, kinds, visualizers and
# rooms, Display Hall and Night Beach, stay for the files that use them)
# (v50, round 22: "can u add more detail into the models and make it more industrial looking" - its Industrial
# Detail)
preset('SM_PRESSLINE', 'Press Line', SONG, 'MOD_BUILD',
       'A stamping line on a factory floor, built heavy: the conveyor stepping the blanks a station on every beat, three '
       'hydraulic presses on bolted I-beam frames coming down faster and faster to strike exactly on the kick, the '
       'snare and the hats, the dies glowing hot, sparks flying, stack lights flashing amber on every strike, in worn '
       'grimy paint, chrome and bare steel',
       look='PRESS_LINE', env='VOID', palette='STEEL', kind='SCENES',
       rig=('SM_FACTORY', {'lamp_hats_W': 850.0, 'lamp_kick_W': 1300.0, 'lamp_snare_W': 1000.0, 'threshold': 1.0}))
preset('SM_MUSICBOX', 'Music Box', SONG, 'SOUND',
       'A music box playing the song: its hits as pins on a turning brass drum - kicks on the low teeth, the bass, the '
       'snares, the hats on the high teeth - each pin plucking its tooth exactly as the hit sounds, the tooth ringing '
       'and glowing, a ring of light from its tip, a governor fan spinning',
       look='MUSIC_BOX', env='VOID', palette='STEEL', kind='SCENES', rig='SM_LAMP')
preset('SM_WAVEMACHINE', 'Wave Machine', SONG, 'MOD_WAVE',
       'A wave machine: seventy-two rods on a torsion wire, every kick twisting a pulse in from the left and every '
       'snare from the right, crossing in a bar and coming back off the far end upside down, the hats\' ripples, the '
       'bass swinging it in a standing wave on the beat, the tips glowing as they\'re thrown',
       look='WAVE_MACHINE', env='VOID', palette='STEEL', kind='WAVEFORMS', rig='SM_STRIPS')
preset('SM_HARMONOBAR', 'Harmonograph One Bar', SONG, 'CURVE_NCURVE',
       'Harmonograph locked to the bar: a new figure on every downbeat, the last one flashing and swelling out as it '
       'fades, drawn a beat at a time - each beat\'s stretch snapping out from the beat with a bead at its end',
       look='HARMONO_BAR', env='VOID', palette='STEEL', kind='LINES', rig='SM_BLACKBOX')
preset('SM_HARMONO2BAR', 'Harmonograph Two Bars', SONG, 'CURVE_NCURVE',
       'Harmonograph locked to two bars: a new figure on every other downbeat, the last one flashing and swelling out '
       'as it fades, drawn a beat at a time - each beat\'s stretch snapping out from the beat with a bead at its end',
       look='HARMONO_2BAR', env='VOID', palette='STEEL', kind='LINES', rig='SM_BLACKBOX')

# ==================================================================================================== v50
# Round 22 ("the audio reactive presets where not my favorite- lets try to stick with modular techniques that dont
# require much model building if any"; asked, the user picked all three: fields on simple shapes, remixes of Mixxer's
# pieces, shader and screen looks): patches of two modules - viz/groups_v50.py's MX Cloner (simple shapes cloned and
# moved by the song) and MX Screen (the song carried to a shader), viz/surfaces_v50.py, viz/looks_v50.py - and the
# favourites through the new screen and glitch Color Corrections. Nothing modelled.
MODULAR = 'Modular'
preset('MD_CUBEWAVE', 'Cube Wave', MODULAR, 'MESH_GRID',
       'A field of square columns, each as tall as its band - the lows in the middle - a wave rolling out from the '
       'middle on the beat and every kick a ring racing out across the field, their tops and edges lit orange to '
       'cyan under the strip lights',
       look='CUBE_WAVE', env='VOID', palette='STEEL', kind='TERRAIN', rig='SM_STRIPS')
preset('MD_TWISTTUNNEL', 'Twist Tunnel', MODULAR, 'FORCE_VORTEX',
       'A tunnel of thin square frames: each frame turning a quarter on the beat as the beat reaches it, so every '
       'beat races away down the tunnel as a twist, every kick a swell of light going with it, magenta near to cyan '
       'far',
       look='TWIST_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS', rig=('SM_BLACKBOX', {'bloom': 0.55}))
preset('MD_PHASERINGS', 'Phase Rings', MODULAR, 'PHYSICS',
       'A pendulum wave in the round: a bead of light going round each of twenty-four rings, each ring once more a '
       'phrase than the one inside it, so they line up in a spoke on the phrase\'s downbeat and wind into spirals and '
       'petals between, each as big as its band, trailing',
       look='PHASE_RINGS', env='VOID', palette='STEEL', kind='RINGS', rig=('SM_BLACKBOX', {'bloom': 0.6}))
# (v51, round 23: Tile Turn dropped on the Modular 1 page - its Look stays, off the panel, for the files that use it)
preset('MD_PLASMALINES', 'Plasma Lines', MODULAR, 'MOD_WAVE',
       'A demo-scene plasma drawn only as its contour lines of light, the waves stepping into a new pattern on every '
       'beat and flowing, every kick thickening the lines, the spectrum across the screen lighting them',
       look='PLASMA_LINES', env='VOID', palette='STEEL', kind='LINES',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_MOIRE', 'Moire', MODULAR, 'FORCE_HARMONIC',
       'Two families of fine rings of light round centres stepping round on the beat and the bar, as far apart as the '
       'bass, their interference blooming into big moving shapes, a grating turning over them',
       look='MOIRE', env='VOID', palette='STEEL', kind='RINGS',
       rig=('SM_BLACKBOX', {'bloom': 0.4, 'threshold': 0.75}))
preset('MD_VIDEOSYNTH', 'Video Synth', MODULAR, 'SEQ_HISTOGRAM',
       'An analogue video synth\'s patch: oscillator bars jumping up an octave on every beat, a circle or diamond as '
       'big as the kick keying them, folded harder as the song gets louder, colourised in flat steps that turn on '
       'each bar',
       look='VIDEO_SYNTH', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.3, 'threshold': 0.85}))
preset('MD_RASTERBARS', 'Raster Bars', MODULAR, 'ALIGN_JUSTIFY',
       'The Amiga\'s copper bars: eight bars of light weaving through each other on the beat, each pair as thick as '
       'its drum - kick, snare, hats, bass - shaded round like neon tubes over a slow copper sky',
       look='RASTER_BARS', env='VOID', palette='STEEL', kind='LINES',
       rig=('SM_BLACKBOX', {'bloom': 0.5, 'threshold': 0.8}))
# (v51, round 23 - Modular 2: four more patches of the Cloner, each with one of its v51 options, and four more
# pictures on the Screen: viz/looks_v51.py, viz/surfaces_v51.py)
preset('MD_SPECTRUMTUBE', 'Spectrum Tube', MODULAR, 'MESH_CYLINDER',
       'Inside a tube lined with columns, each ring of them the spectrum round it - the lows at the bottom, the highs '
       'overhead - the song coming at you down the tube so every sixteenth is a ring rushing at you and every beat '
       'lands as it reaches you, crimson at the bottom to violet overhead',
       look='SPECTRUM_TUBE', env='VOID', palette='STEEL', kind='TUNNELS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_SPECTROGRAM', 'Spectrogram', MODULAR, 'GRAPH',
       'A spectrogram built of thin columns: the front row the spectrum now, lows on the left, each row behind it a '
       'sixteenth earlier, so two bars of the song lie in the field and flow away from you, every kick a ridge '
       'travelling back, green to blue',
       look='SPECTROGRAM', env='VOID', palette='STEEL', kind='WAVEFORMS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_WAVEDOTS', 'Wave Dots', MODULAR, 'PARTICLES',
       'A field of dots seen from above, each going round its own little circle a little later than the one inside '
       'it, so ripples roll out of the middle as they bunch and spread, wider and bigger as their band plays, every '
       'kick a ring racing out, amber to pink',
       look='WAVE_DOTS', env='VOID', palette='STEEL', kind='TERRAIN', rig=('SM_BLACKBOX', {'bloom': 0.55}))
preset('MD_HEXTWIST', 'Hex Twist', MODULAR, 'MOD_SCREW',
       'A tunnel of hexagon frames each turning a sixth on the beat as it reaches it, clicking onto itself, the turns '
       'racing away from you, the frames orbiting a beat behind each other so the tunnel coils like a corkscrew, '
       'amber near to crimson far',
       look='HEX_TWIST', env='VOID', palette='STEEL', kind='TUNNELS', rig=('SM_BLACKBOX', {'bloom': 0.55}))
preset('MD_POLARTUNNEL', 'Polar Tunnel', MODULAR, 'VIEW_PERSPECTIVE',
       'The demo-scene tunnel: a grid of fine lines of light flying at you, jumping forward and turning a step on '
       'every beat, its cells lit like data and flashing on the kick, a ring of light flying out of the dark to land '
       'on each beat',
       look='POLAR_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_METABALLS', 'Metaball Lines', MODULAR, 'META_BALL',
       'Blobs of light as big as their drums - kick, snare, hats, bass - stepping round on the beat and merging, drawn '
       'only as the contour lines of their field like a glowing map',
       look='METABALL_LINES', env='VOID', palette='STEEL', kind='LINES',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_KALEIDOFRACTAL', 'Kaleido Fractal', MODULAR, 'MOD_ARRAY',
       'A kaleidoscope folded into a Kali-set fractal: a lace of glowing filaments, bold petals over fine filigree, '
       're-forming on every beat, zooming in on the kick',
       look='KALEIDO_FRACTAL', env='VOID', palette='STEEL', kind='RINGS',
       rig=('SM_BLACKBOX', {'bloom': 0.4, 'threshold': 0.8}))
preset('MD_MATRIXRAIN', 'Matrix Rain', MODULAR, 'CONSOLE',
       'Columns of glyphs raining down a cell at a time on the 16ths, each column\'s trail as long as its band of the '
       'spectrum, the heads white-hot and flaring on the kick',
       look='MATRIX_RAIN', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.5, 'threshold': 0.75}))
# (v52, round 24 - Modular 3: six more pictures on the Screen and three patches of the Cloner's Line:
# viz/looks_v52.py, viz/surfaces_v52.py)
preset('MD_RADARSWEEP', 'Radar Sweep', MODULAR, 'LIGHT_AREA',
       'A radar\'s round screen in green phosphor: the sweep going round once a bar with its afterglow, targets drawn '
       'again each time it passes them - as many as the song is loud - swelling on the kick, a ping going out on every '
       'beat',
       look='RADAR_SWEEP', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_LISSAJOUS', 'Lissajous Scope', MODULAR, 'IPO_SINE',
       'A vector scope\'s green trace on its graticule: a Lissajous figure changing shape on every bar, its phase '
       'drifting with the beats and the bass, as big as the song is loud, punched out by the kick',
       look='LISSAJOUS_SCOPE', env='VOID', palette='STEEL', kind='WAVEFORMS',
       rig=('SM_BLACKBOX', {'bloom': 0.5, 'threshold': 0.75}))
preset('MD_CIRCUITTRACES', 'Circuit Traces', MODULAR, 'NODE_COMPOSITING',
       'A dark circuit board of traces in one maze, pulses of light running along them a cell on every beat - as many '
       'as the band under them is loud - vias, copper pours and chips, the traces flashing on the kick',
       look='CIRCUIT_TRACES', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_HEXHUD', 'Hex HUD', MODULAR, 'SEQ_CHROMA_SCOPE',
       'A honeycomb of data cells lit by a ring going out on every beat, a scan line climbing once a bar and flickers '
       'on the hats, readouts changing on the beat, a few flashing orange on the snare',
       look='HEX_HUD', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.4, 'threshold': 0.8}))
preset('MD_DATAWALL', 'Data Wall', MODULAR, 'MOD_MULTIRES',
       'A control room\'s wall of panels - spectrum bars, gauges with needles, rows of numbers, scope traces, '
       'blinking dots - all reading the song, dealt again every eight bars, flashing red on the snare',
       look='DATA_WALL', env='VOID', palette='STEEL', kind='HUDS',
       rig=('SM_BLACKBOX', {'bloom': 0.35, 'threshold': 0.8}))
preset('MD_WARPGRID', 'Warp Grid', MODULAR, 'MOD_LATTICE',
       'A grid of light like spacetime fabric pulled into a well by every kick with a ring rippling out, pushed out by '
       'the snare, the bass\'s well circling, blue turning magenta where it warps',
       look='WARP_GRID', env='VOID', palette='STEEL', kind='LINES',
       rig=('SM_BLACKBOX', {'bloom': 0.45, 'threshold': 0.75}))
preset('MD_PULSARRIDGES', 'Pulsar Ridges', MODULAR, 'IPO_ELASTIC',
       'The Unknown Pleasures cover, live: 44 white ridge lines on black, the front one the spectrum now, each one '
       'behind it a sixteenth later, so the song comes at you through them and every kick lands on the front line, '
       'the whole field flashing on the beat, each hiding the ones behind',
       look='PULSAR_RIDGES', env='VOID', palette='STEEL', kind='WAVEFORMS', rig=('SM_BLACKBOX', {'bloom': 0.35}))
preset('MD_LINETUNNEL', 'Line Tunnel', MODULAR, 'MESH_TORUS',
       'Flying down a tunnel of rings of light, each the spectrum round it pulled in from the wall, the song coming at '
       'you so every beat lands as it reaches you, the nearer rings hiding the farther, cyan to violet',
       look='LINE_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_SONARRINGS', 'Sonar Rings', MODULAR, 'PROP_CON',
       'Concentric rings of light facing you, each the spectrum round it pushed out, a ping racing out from the '
       'middle to the edge on every beat and the kick throwing the rings out, like sonar, amber to pink',
       look='SONAR_RINGS', env='VOID', palette='STEEL', kind='RINGS', rig=('SM_BLACKBOX', {'bloom': 0.55}))
# (v53, round 25 - Modular 4: six more pictures on the Screen - signals and data, two of them reading the song's
# recent past - and three patches of the Cloner's wire mesh)
preset('MD_WATERFALL', 'Signal Waterfall', MODULAR, 'SEQ_HISTOGRAM',
       'A radio\'s waterfall display: the spectrum scrolling down the screen as it plays, black through blue and cyan '
       'to white where it is loud, each kick a line across it, the spectrum now traced above it, the beats ruled '
       'across, the whole display pumping with the kick',
       look='SIGNAL_WATERFALL', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.4}))
preset('MD_STRIPCHART', 'Strip Chart', MODULAR, 'GRAPH',
       'A chart recorder: five pens - kick, snare, hats, bass and vocals - drawing on green grid paper scrolling to '
       'the left, the beats ruled down it, each pen\'s level now in two digits beside it, the print head flaring on '
       'the kick',
       look='STRIP_CHART', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.4}))
preset('MD_COLLIDER', 'Collider', MODULAR, 'FORCE_CHARGE',
       'A particle detector\'s event display: a collision in the middle on every beat throwing out two jets of curling '
       'tracks, a burst on the kick, hits on the tracker\'s layers and the calorimeter\'s towers rising where the jets '
       'land',
       look='COLLIDER', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_CONSTELLATION', 'Constellation', MODULAR, 'STICKY_UVS_DISABLE',
       'A digital radio\'s constellation diagram: a symbol sliding onto its point of the sixteen on every 16th, the '
       'clusters speckled round them, scattered by the hats and breathing with the kick, the grid turning a step each '
       'bar',
       look='CONSTELLATION', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_TERMINAL', 'Terminal', MODULAR, 'CONSOLE',
       'An amber console typing out lines two a beat - words, hex dumps, settings and headers - scrolling up as each '
       'starts, the phosphor flaring on the beat, a cursor blinking, a progress bar filling once a bar, the typing '
       'line in reverse video on the kick and red on the snare',
       look='TERMINAL', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.4}))
preset('MD_EYEDIAGRAM', 'Eye Diagram', MODULAR, 'IPO_BOUNCE',
       'An oscilloscope\'s eye pattern: a four-level signal\'s last ten symbols laid over each other, a new trace '
       'every 16th, the three eyes opening and flaring on the kick and blurring with the hats, the crowded rails '
       'brightest',
       look='EYE_DIAGRAM', env='VOID', palette='STEEL', kind='WAVEFORMS', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_WIRETERRAIN', 'Wire Terrain', MODULAR, 'MOD_WIREFRAME',
       'A wireframe landscape of the spectrum flying at you a row a beat, each row the song at the moment it reaches '
       'the front, so every kick\'s ridge lands on the beat; lit by the song now, hidden lines hidden, cyan to blue',
       look='WIRE_TERRAIN', env='VOID', palette='STEEL', kind='WAVEFORMS', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_WIRETUNNEL', 'Wire Tunnel', MODULAR, 'MOD_SCREW',
       'Flying down a wireframe tunnel of rings and the lines along it, a ring a beat, each ring the spectrum round it '
       'and the song at the moment it reaches you, so every kick lands as a ring passes; green to blue',
       look='WIRE_TUNNEL', env='VOID', palette='STEEL', kind='TUNNELS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_POLARWEB', 'Polar Web', MODULAR, 'PROP_PROJECTED',
       'A web of rings and spokes of light facing you, pushed out by the spectrum round it, a ping racing out on every '
       'beat and the web clicking round a notch, the turn rippling out from the middle; teal to white',
       look='POLAR_WEB', env='VOID', palette='STEEL', kind='RINGS', rig=('SM_BLACKBOX', {'bloom': 0.55}))
# (v54, round 26 - Modular 5, techniques: "hey could u do another round of new audio reactive technique presets?" -
# the patches of two new modules: Chaos (iterated maps) and Automaton (cellular automata))
preset('MD_FRACTALFLAME', 'Fractal Flame', MODULAR, 'MOD_PARTICLES',
       'Neb Motion\'s JWildfire fractal flame: a shell of glowing points thrown through three swirling maps, stepping '
       'to a new shape on every beat, bent by the bass, thrown out and flashed by the kick; amber to crimson',
       look='FRACTAL_FLAME', env='VOID', palette='STEEL', kind='CORES', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_CLIFFORDDUST', 'Clifford Dust', MODULAR, 'FORCE_HARMONIC',
       'Clifford Pickover\'s strange attractor in light dust: loops re-forming as its a and b step round on every '
       'beat, bent by the bass, thrown out and flashed by the kick; teal to blue',
       look='CLIFFORD_DUST', env='VOID', palette='STEEL', kind='LINES', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_JULIADUST', 'Julia Dust', MODULAR, 'OUTLINER_OB_POINTCLOUD',
       'A Julia set\'s edge in dust, its c walking round the Mandelbrot set\'s heart a step every beat - lace, '
       'rabbits, dendrites - each stretch lit by its band, thrown out by the kick; violet to pink',
       look='JULIA_DUST', env='VOID', palette='STEEL', kind='RINGS', rig=('SM_BLACKBOX', {'bloom': 0.55}))
preset('MD_LIFEBAR', 'Life Bar', MODULAR, 'LIGHTPROBE_VOLUME',
       'CGMatter\'s Game of Life on a green phosphor grid: a generation every 16th from a soup the song seeds every '
       'four bars, each column as full as its band; every kick drops a glider in and flashes the live cells, the dead '
       'leaving an afterglow',
       look='LIFE_BAR', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_BRAINSTORM', 'Brain Storm', MODULAR, 'FORCE_TURBULENCE',
       'Brian\'s Brain: cells fire, die and rest, so storms of waves and gliders tear across the grid from the seed '
       'the song plants every two bars; every kick sparks new fires; cyan, the dying trailing blue',
       look='BRAIN_STORM', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_RULE30', 'Rule 30', MODULAR, 'TEXTURE',
       'Wolfram\'s Rule 30 printed like a strip printer, a new row every 16th and the rows moving up, seeded from the '
       'song every eight bars, every kick flipping cells of the new row so the pattern forks; amber',
       look='RULE_30', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_TWISTER', 'Twister', MODULAR, 'MOD_SCREW',
       'The demo scene\'s twister: five square bars turning a quarter on every beat as a wave of twist climbs them, '
       'only the faces toward you drawn, rows of data scrolling up them as loud as each bar\'s band, the edges '
       'flashing on the kick',
       look='TWISTER', env='VOID', palette='STEEL', kind='LINES', rig=('SM_BLACKBOX', {'bloom': 0.45}))
preset('MD_VECTORMON', 'Vector Monitor', MODULAR, 'MESH_CUBE',
       'A vector display\'s beam drawing a wireframe cube round a counter-turning octahedron, a quarter turn on every '
       'beat, over a ground grid flowing toward you; the kick punches it out, the hats jitter the beam, the snare '
       'jumps the picture',
       look='VECTOR_MONITOR', env='VOID', palette='STEEL', kind='HUDS', rig=('SM_BLACKBOX', {'bloom': 0.5}))
preset('MD_ARROWFIELD', 'Arrow Field', MODULAR, 'ORIENTATION_CURSOR',
       'CGMatter\'s arrows aiming at wandering dots: a field of needles pointing where the four drums, wandering the '
       'screen as charges, pull them - longer and brighter the harder they are pulled, in the colour of the drum '
       'pulling hardest',
       look='ARROW_FIELD', env='VOID', palette='STEEL', kind='WAVEFORMS', rig=('SM_BLACKBOX', {'bloom': 0.45}))


def _remix(key, label, icon, base, vfx, desc, **over):
    """v50: a favourite through one of the new screens or glitches - the preset it is made from, copied, with a
    screen-effects chain (vfxpresets: MOSH_BAR, SORT_HITS, EINK_DRAW) timed to it, of its gallery kind."""
    import copy
    from . import defaults, kinds
    spec = copy.deepcopy(defaults.PRESETS[base][4])
    spec.update(copy.deepcopy(over))
    spec['vfx'] = vfx
    spec['mix_of'] = base
    spec['kind'] = kinds.preset_kind(base)
    preset(key, label, MODULAR, icon, desc, **spec)


_remix('MD_MOSHCORNERS', 'Moshed Corners', 'MESH_PLANE', 'DK_RINGCORNERS', 'MOSH_BAR',
       'Ring Corners datamoshed: the keyframe lost on every bar\'s downbeat just as the tunnel whips round its corner, '
       'so the rings smear and drag into the next straight in blocks, the colours slipping apart, a smaller mosh on '
       'every kick')
_remix('MD_SORTEDCORONA', 'Sorted Corona', 'LIGHT_SUN', 'IM_CORONABURST', 'SORT_HITS',
       'Corona Burst pixel-sorted: every bright wisp of the corona pulled out into streaks hanging off it, the '
       'streaks running longer on every kick as the shells of wisps are thrown')
_remix('MD_EINKHARMONO', 'E-Ink Harmonograph', 'CURVE_NCURVE', 'SM_HARMONOBAR', 'EINK_DRAW',
       'Harmonograph One Bar on an e-reader: each figure drawn in ink on a grey-white page a beat at a time, the '
       'page refreshing - a flash of black and its negative - on every downbeat as the new figure starts')
# (v51, round 23 - Modular 2: four more remixes, through the pixel sorts the user loved, a datamosh and a bit crush)
_remix('MD_SORTEDSTORM', 'Sorted Storm', 'LIGHT', 'DK_HYPERSTORM', 'SORT_STORM',
       'Hyperspace Storm pixel-sorted: the lightning and the lit cloud pulled into streaks hanging down off them, '
       'longer on every snare as the bolts strike')
_remix('MD_SORTEDTWIST', 'Sorted Twist', 'FORCE_VORTEX', 'MD_TWISTTUNNEL', 'SORT_SIDE',
       'Twist Tunnel pixel-sorted sideways: the frames\' light pulled into streaks running off to the right, longer '
       'on every kick as each twist races away')
_remix('MD_MOSHCANYON', 'Moshed Canyon', 'IPO_EASE_IN_OUT', 'DK_ISOCANYON', 'MOSH_BAR',
       'Isoline Canyon datamoshed: the keyframe lost on every bar\'s downbeat, the contour-lined walls dragged and '
       'smeared into the next bar in blocks, the colours slipping apart, a smaller mosh on every kick')
_remix('MD_CRUSHEDWISP', 'Crushed Wisp', 'STROKE', 'DK_DATAWISP', 'CRUSH_KICK',
       'Data Wisp bit-crushed: every kick crushes the glowing fibres to a few bits a channel and holds them along '
       'their rows, clean again between the hits')
# (v52, round 24 - Modular 3: three favourites not remixed yet, through a tube rolling, a rising sort and a mosh)
_remix('MD_ROLLINGHUD', 'Rolling HUD', 'MESH_CIRCLE', 'DK_HUDOPEN', 'TUBE_ROLL',
       'HUD Tunnel Open on an old tube: its vertical hold slipping on every bar\'s downbeat so the picture jumps up '
       'with the black bar between frames showing, under dots and scan lines, glowing on the kick')
_remix('MD_RISINGCORE', 'Rising Core', 'MESH_CIRCLE', 'DK_CORERING', 'SORT_RISE',
       'Core Ring pixel sorted: the bright runs of the ring and its core pulled upward into streaks rising off them '
       'like heat, longer on every kick')
_remix('MD_MOSHEDWAVE', 'Moshed Wave', 'MESH_GRID', 'MD_CUBEWAVE', 'MOSH_SNARE',
       'Cube Wave datamoshed: on every snare the keyframe is lost and the field of columns smears and drags in blocks '
       'into the next beat, the colours slipping, a smaller mosh on the kick')
# (v53, round 25 - Modular 4: three more favourites not remixed before - Line Tunnel ("this one looks sick"), Circuit
# Traces and Glitch Panels - through a hologram, a sort hanging down and an old tube's reception)
_remix('MD_HOLOTUNNEL', 'Holo Tunnel', 'MESH_TORUS', 'MD_LINETUNNEL', 'HOLO_SNARE',
       'Line Tunnel projected as a hologram: the rings rushing at you in one colour of light with scan lines rolling '
       'up through them and a flicker, bands of the tunnel torn sideways on every snare, glowing on the kick')
_remix('MD_SORTEDTRACES', 'Sorted Traces', 'NODE_COMPOSITING', 'MD_CIRCUITTRACES', 'SORT_DRIP',
       'Circuit Traces pixel-sorted: every pulse of light and lit trace pulled down into streaks dripping off the '
       'board, running longer on every kick as the pulses hop a cell')
_remix('MD_STATICPANELS', 'Static Panels', 'MOD_LATTICE', 'DK_GLITCH', 'RF_SNARE',
       'Glitch Panels on an old tube losing its signal: the HUD panels flown through under scan lines and dots, the '
       'picture breaking into snow with a ghost to the right on every snare, glowing on the kick')


def _slip(key, label, icon, base, look, desc, **over):
    """v54: a favourite Screen picture in time slip (CGMatter's time displacement on the Screen's v54 History By
    Radial and Blocks) - the preset it is made from, copied, on a Look of its own that draws the same picture at each
    point's own moment."""
    import copy
    from . import defaults, kinds
    spec = copy.deepcopy(defaults.PRESETS[base][4])
    spec.update(copy.deepcopy(over))
    spec['look'] = look
    spec['mix_of'] = base
    spec['kind'] = kinds.preset_kind(base)
    preset(key, label, MODULAR, icon, desc, **spec)


# (v54, round 26 - Modular 5: three favourites in time slip - Circuit Traces, Hex HUD and Radar Sweep, kept on the
# Modular 3 page)
_slip('MD_SLIPTRACES', 'Slipped Traces', 'NODE_COMPOSITING', 'MD_CIRCUITTRACES', 'SLIPPED_TRACES',
      'Circuit Traces in time slip: blocks of the board dealt a beat or two late on every beat, their pulses out of '
      'step with the rest, cut sharp at the blocks\' edges and tinted pink, the board still flashing on the kick')
_slip('MD_ECHOHEX', 'Echo Hex', 'SEQ_CHROMA_SCOPE', 'MD_HEXHUD', 'ECHO_HEX',
      'Hex HUD in time slip by rings: each ring of the honeycomb a whole beat further back going out, so every '
      'beat\'s light echoes outward a step at a time, the outer rings tinted violet')
_slip('MD_SPIRALRADAR', 'Spiral Radar', 'LIGHT_AREA', 'MD_RADARSWEEP', 'SPIRAL_RADAR',
      'Radar Sweep in time slip: further out, further back - two beats at the rim - so the sweep curls into a spiral '
      'arm and the pings bend into it, the scope still flashing on the kick')
