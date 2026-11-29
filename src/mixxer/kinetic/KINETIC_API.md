# Kinetic API (Python) - `kinetic`  (v1.6.0, round 6)

The Kinetic add-on is a normal Python package, so every feature also works headless (background Blender, no UI):

```python
import sys; sys.path.insert(0, '<folder containing kinetic>')
from kinetic import core, fx, motion, preview, sanctus, nodes, materials, props, scatter, gnfx, weather, world
from kinetic import geofx, looks, surface, vegetation, paint
```

Scope: materials, textures, lights and effects. Camera shots are a separate skill (Machine Shot Lab); here the camera
only frames the effect - `preview.preview_orbit` (slow drift) or `Ctx.closeup` in the registries.

## core - keys, timing presets, drivers
| call | does |
|---|---|
| `core.spec(preset, v0, v1, f0, f1, strength=2)` | list of `K` keys for a timing preset |
| `core.key_preset(id, path, index, preset, v0, v1, f0, f1, strength=2, deg=None, cycles=None)` | keys a channel (`rotation_euler` is in degrees by default; `cycles='REPEAT' / 'REPEAT_OFFSET'` loops) |
| `core.anim(id, path, index, [K(...), ...], noise=..., cycles=...)` | F-curve with exact handles (slopes `vel/vin/vout`, handle fractions `inn/out`) |
| `core.driver(id, path, index, expr, [(name, target_id, data_path), ...])` | scripted driver (use simple expressions) |
| `core.socket_path(node, socket)` | `nodes["Group"].inputs[3].default_value` |
| `core.ensure_control(name, {'prop': 0.0})` | control empty with custom properties (one curve drives many channels) |
| `core.fcurves_of(id)`, `core.new_fcurve(...)`, `core.remove_fcurve(...)` | 5.x layered-action helpers |

Presets: `linear`, `hard_s` 1-3, `expo_s`, `inverse_s` 1-3, `landing` 1-3, `glide` 1-3, `launch` 1-3, `overshoot` 1-3,
`bounce` 1-3, `hold`, `step` (strength 2 is the default).

## sanctus - the library from code
| call | does |
|---|---|
| `sanctus.library_path()` | `.../Sanctus-Library/lib` |
| `sanctus.find(q, kind=None, category=None, animated=None, engine=None)` | catalog search (`animated=True/'time'/'progress'/'gn_time'`, `engine='E'` keeps EEVEE-capable) |
| `sanctus.entry(name)`, `sanctus.describe(name)` | catalog entry / printable summary with every parameter |
| `sanctus.load(stem, preset=None)` | append a material (preset index or name) or a node group / GN asset; reused if already loaded |
| `sanctus.assign(objs, mat, names=None)` | put it in every slot, or only slots whose material is in `names` |
| `sanctus.set_params(mat, **{'Rust Progress': 0.4, 'Scale': 2})` | set main-group inputs |
| `sanctus.set_coords(mat, empty)` | feed `Vector` / `Replace Vector` with the empty's Object coordinates (continuous across parts) |
| `sanctus.ensure_uvs(objs, scale=1.0)` | box-projected UVs for meshes that have none |
| `sanctus.drive_time(mat, pname=None, scale=1.0, offset=0.0, every=None)` | frame driver on the time input (`scale=0, offset=v` freezes it at v) |
| `sanctus.key_param(mat, name, v0, v1, f0, f1, preset)` | keyframe a parameter (progress inputs) |
| `sanctus.drive_param(mat, name, control, prop, expr='p')` | drive a parameter from a control property |
| `sanctus.step_seed(mat, 'Seed', every=2)` | seed boil |
| `sanctus.main_node(mat)`, `sanctus.socket(mat_or_node, name)` | the Sanctus group node / `(node, input socket)` for a parameter name |
| `sanctus.engine_notes(name)` | Cycles-only / UV / displacement warnings |

## fx - machine-wide spin-off effects (17), with patterns and shared settings
| call | does |
|---|---|
| `fx.FX` | registry: key -> label, builder, inspired-by ids, target, transparent, time-driven, `patterns` |
| `fx.pattern_items(key)` | the pattern choices of an effect (first = default) |
| `fx.ensure_space(objs, forward=(1,0,0))` | `KFX_Space` empty scaled to the objects' box (machine space) |
| `fx.wrap(objs, key, space=None, control=None, target=None, names=None, params=None, prop='progress', pattern=None, materials=None)` | insert the effect group in every material (or `names`, `materials`, or `target='paint'/'lights'`); `params` set the shared Settings group; `prop` picks the control property (e.g. `'wet'` so a second effect runs on its own curve) |
| `fx.key_progress(control, preset, f0, f1, v0=0, v1=1, strength=2, prop='progress')` | key the control property |
| `fx.unwrap(objs, key=None)` | remove effects (and their settings nodes), reconnect originals |
| `fx.ensure_group(key, pattern=None, rebuild=False)` | the effect group, e.g. `KFX_Dissolve_Cells` (built on first use; rebuilt when `fx.VERSION` changes) |
| `fx.ensure_settings(grp, params)` / `fx.settings_nodes(sg)` / `fx.active_settings(objs)` | the shared `"<group> Settings"` node group: one Value / RGB / Combine XYZ node per effect input, feeding every wrapped material - change a colour there once and the whole machine follows |
| `fx.build_all(rebuild=True, patterns=False)` | build (and asset-mark) every group, optionally every pattern variant |
| `fx.classify(mat)` | `'paint'`, `'lights'` or `'other'` |

Effect keys (patterns in brackets): `scan_reveal`, `dissolve`, `wire_reveal`, `blueprint` [sweep, radial, ring, cells,
blocks, noise, slices, spiral]; `hologram`, `glitch`; `rust_over`, `paint_peel`, `mud_rise`, `wet_down`, `heat_up`,
`overgrowth`; `color_shift`, `strobe`, `caustic_wash`, `led_skin` [dots, hex, strips], `thin_film` (Cycles only).
Pattern inputs: `Direction` (sweep / order), `Center` (radial, ring, spiral; machine space, z 0 = ground),
`Cell Scale`, `Randomness`. Chunk patterns (cells, blocks, slices) read best with `linear` timing.
`rust_over` settings: `Spots`, `Streaks`, `Softness` (front width), `Scale`, `Bump`, `Ground Bias`, `Crevice Bias`, and
for close-ups `Spot Variety` (random spot sizes, some cells clean) and `Grain` (pits and flakes inside the rust); both
0 by default, so older looks render the same.
`mud_rise` (round 4): `Splash Shape` 0..1 - 0 = the old round dots; 1 = thrown mud: ragged splats up to ~10 cm, blobs
with droplets round them, a fine spray, dense right above the caked mud over a thin dirt film and thinning to specks
higher up, landing in clumps; most dried pale with a darker rim, a few fresh and dark. `Crack Detail` 0..1 - the dry
crust cracks only in patches, at two sizes, uneven width, curled lips, missing flakes, a shade per flake. Both 0 by
default. Cement = `mud_rise` with grey `Mud Wet` / `Mud Dry`, `Dry Crust` 0 (see `surface.CEMENT_MUD`).
`mud_rise` (round 5): `Crack Sharpness` 0..1 - 1 = straight, angular cracks with crisp edges, each flake a flat plate
tilted on its own, the irregularity only in the fine detail (0 = round 4's warped, softened network). Quarry dust, red
clay and tar (T14 / T15 / T13) are `mud_rise` colour sets with it at 1.
`mud_rise` (round 6): `Crack Flat` 0..1 - 1 = cracks only on flat areas, none along edges, bends or curved panels (a
Bevel-node flatness mask: Cycles; EEVEE cracks everywhere); `Crack Edge` (m) - how far from an edge the cracks stay;
`Crack Amount` 0..1 - how much of the dry crust cracks (1 = about half of it). T08 / T14 / T15 use 1.0 / 0.05 / 0.45.
`wet_down`: `Clear Water` 0..1 - drips, drops and rivulets read as clear water (sharp glints) instead of dark patches.
Group interface: `Shader`, `Vector` (machine space 0..1), `Size` (box metres), `Progress` + the effect's settings.
Time-driven groups contain a Value node `KFX_Time` driven by `frame / 24`.
Builders: `fx_reveal` (scan, dissolve, wire, blueprint, hologram, glitch), `fx_weather` (rust, peel, mud, wet, heat,
overgrowth), `fx_light` (colour shift, strobe, caustic wash, LED skin, thin film); shared fields in `fxlib`.

## scatter - 3D growth that follows an effect
| call | does |
|---|---|
| `scatter.scatter_grow(objs, kind='moss'/'grass'/'mud'/'splash'/'drops', space, control, prop='progress', density=300, size=1.0, params=None, surface=None, instances=None)` | GN scatter over a decimated surface proxy; moss cushions / grass tufts (up-facing) grow where `overgrowth` has reached, mud clumps inside the `mud_rise` line, `splash` = flat lobed splats in a band just above the mud line, `drops` = clear 3D water droplets everywhere (Progress = how many; they cast no shadow, or Cycles darkens the paint under each one). `params`: Scale, Up Bias, Ground Bias, Height, Lag, Min Up, Seed (match the shader effect), and (1.5) **Crevice** 0..1 + Crevice Depth (m): keep the growth in the corners, gaps and pockets where dirt collects - 1 = only there, nothing on open, smooth panels (the natural-growth answer to the N04 note; ~0.75 still lets a little onto the panels). `surface=` reuses an earlier scatter's proxy; `instances=` any collection instead of the built-in shapes (e.g. the vegetation library tussocks, or the Sanctus moss generator's `sl_moss` cushions). (1.6) The moss cushions are low, lumpy mounds - dark olive, velvety leaf tips, a few dead brown ones (`KIN_MossTuft2`); round 5's smooth domes read as peas |

## materials - stand-alone materials
| call | does |
|---|---|
| `materials.simple(name, color, rough, metal, coat, emission, strength)`, `banded`, `wood`, `concrete`, `glass` | prop materials |
| `materials.mud_ground(name, center, heading, wet, puddles, ruts, gauge, rut_width, tread, rain, mud, mud_dark)` | muddy floor: two rutted lanes along `heading` through `center`, pebbles, puddles in the natural low patches (Value node `KIN_Puddles` can be keyed), wet shine, rain ripples (`rain` > 0). `ruts=0` + dark colours = wet asphalt |
| `materials.rain_streak(name, color, glow, opacity)` | drop / splash material (instancer attribute `kin_fade`) |
| `materials.ground_mesh(center, size=30, segments=1000, hide=('STAGE_Floor',))` | dense ground for displaced floors; casts no shadows (10x faster in EEVEE) |
| `materials.mud_ground_v2(name, center, heading, footprint=(x, half_len, half_w), tracks=TRACKS_TYRE / TRACKS_CRAWLER / [], wet, puddles, rain, crust, pebbles, palette, disp, fade, ground=mesh)` | displaced mud: domain-warped noise (no repeat), wandering ruts with tread (tyre lugs / crawler bars), lumpy berms, clods, two sizes of pebbles, clay / dry patches with cracked crust, puddles that fill flat (`KIN_Puddles` keyable), rain rings; flat under the machine footprint, fading into the stage. Track dicts: `kind` line (`origin`, `angle`, `start`) / arc (`center`, `radius`), `gauge`, `width`, `depth`, `tread`, `smear`, `wander` (m the path sways, default 0.4) |

## props - test subjects that are not machines
| call | does |
|---|---|
| `props.shelf(kinds=('drum','crate','cone','rock','ball','block'))` | a row of props (use with `preview.props_machine`) |
| `props.drum`, `crate`, `cone`, `rock`, `ball`, `block`, `cube` | single props |
| `props.crt_monitor`, `flat_screen`, `tv_wall(rows, cols, screen_mats)`, `glass_pane(mat)` | screens and a glass pane for screen / window shaders |

## weather and world - rain and sky
| call | does |
|---|---|
| `weather.rain_box(center, size, count, speed, drop_length, drop_radius, wind, splashes, loop_frames=90, fps=24, glow, opacity)` | a box of falling rain (GN) that loops seamlessly every `loop_frames`, splash rings on the ground |
| `weather.lightning(frames, energy=60000)` | area-light strikes (2-3 flickers each) and a brief world flash |
| `weather.surface_splashes(objs, density=40, rate=1.4, life=0.3, size=0.07, droplets=10, drop_size=0.012, min_up=0.2, loop_frames=90, fps=24, glow=0.28, opacity=0.7, ring_glow=0.14, ring_opacity=0.6, gravity=1.0, ring_width=0.032)` | raindrops bursting ON the machine (1.5, `KIN_SurfaceSplash2`): each splash turned to its own face's normal - a thin, clear ripple ring lying flat on the face at its height and angle, a crown of droplets thrown up the normal that falls back under gravity; fewer on steep faces (`min_up` = the steepest face that gets any); looping over `loop_frames`. Round 4's flat rings stacked at the heights of the flat tops. (1.6) `min_area=0.035, min_up=0.92, max_faces=8000000`: splashes only on faces within ~23 deg of flat that belong to a flat region (mesh island after a merge by distance) of at least `min_area` m2 - none on piston rods, rails or small parts (`KIN_SurfaceSplash3`); use the full mesh |
| `world.sky_with_sun(t0, t1, f0, f1, preset='linear', sun_peak=7.0, params=None, rotate_z=0)` | the Sanctus sky as the world, Time (hours) animated t0 -> t1, plus a sun lamp keyed to the sky sun (direction, warmth, strength). Defaults Light Intensity 0.07 / BG Intensity 0.6: the sky is very bright, so it only fills and the sun leads |
| `world.sun_angle(T)`, `world.sun_elevation(T)` | the sky's sun: angle = 15 T + 12 deg (rises ~5.2 h, noon ~11.2 h, sets ~17.2 h) |
| `world.sky_day_loop(f0, frames, k=0.6, sun_peak=7, moon=0.6)` | a whole day that loops (frame f0 + frames = f0): night passes (1+k)/(1-k) faster than noon, sun lamp keyed, faint moon lamp at night |
| `world.detailed_clouds(detail=12, rough=0.64, lac=2.3, distortion=0.12, drift=0)` | finer, wispier clouds in a copy of the sky group; `drift` keys the cloud seed so they slowly reshape |
| `weather.rain_coat(mat, preset='drizzle'/'steady'/'downpour', scale=4, coords='world'/'uv', darken=0.72, puddles=0, coat_rough=0.02)` | the Rain Shader as a clear water coat (Coat Normal, IOR 1.33) over any material; Sanctus materials are rebuilt as a Principled from their bakes so their texture stays; `puddles` turns noise patches into standing water. Use `coords='uv'` (box UVs) on machines |
| `weather.soften_rain(near=(1.2, 4.5))` | rain streaks fade near the camera, softer highlights, less glow (no harsh corners) |
| `weather.rain_objects()`, `weather.unlight(receivers, lights=None, name='KIN_NoLight')` | (1.6) light linking: the lights (default: every light in the file) stop lighting the receivers (rain boxes, splashes), so a work light, beacon or flash cannot turn the drops harsh white; Cycles and EEVEE. A light's existing receiver collection is kept and the rain added to it as excluded. Returns the number of lights changed |
| `weather.ground_mist(center, size=(30, 30, 4), density=0.12, height=2.4, scale=0.3, drift=(0.22, 0.06, 0), color, anisotropy=0.35, ground=0.0)` | (1.6) a low, patchy mist volume round the subject: densest at the ground, gone by `height` m above `ground`, broken into slowly drifting 4D-noise banks so it lies in front of and round the subject, not only behind it |
| `weather.rainy_window_natural(name, layers, warp, var_range, fog)` | glass with three layers of Rainy Window drops on warped coordinates: irregular clumps, thin to thick drops, condensation patches (Cycles) |

## gnfx - variants of the Sanctus geometry-node effects
| call | does |
|---|---|
| `gnfx.voxelizer_variant(start='spread'/'top'/'side'/'below', order='up'/'down'/'front'/'back', shape='cube'/'bevel'/'sphere'/'tile'/'gem', tumble, spin_only, drop, side)` | a copy of Voxelizer with a different way in |
| `gnfx.holo_variant(mode='normals'/'core', ray_length)` | Holo Tool copy whose rays leave the mesh along its normals (or converge on a core inside it) |
| `gnfx.bugs_swarms(spots=[(loc, radius, count)], size, random_orbit, emission, firefly)` | several loose swarms instead of one sphere |
| `gnfx.idents(group)`, `gnfx.set_input(mod, name, value)` | GN modifier inputs by name (5.2 `properties.inputs`) |

## geofx - geometry-node effects built from scratch
| call | does |
|---|---|
| `geofx.ball_action(objs, mode, spacing=None, f0=1, f1=90, forward, subdivisions=2, seed=3, overrides=None, keys=None, fps=24)` | the objects as a grid of balls, each in the material of the part it stands for (CC Ball Action in 3D). Modes (`geofx.BALL_MODES`): DROP, MICRO (tiny balls with ball-sized gaps, spacing 0.032), TWIST, SPIRAL (corkscrew funnel unwinding), WRING (wrung like a towel, loops), BLACKHOLE (unpacks out of a point), STRETCH (streaks, snaps back; `overrides={'Stretch Random': 1}` gives every ball its own timing, reach and direction), WAVE, EXPLODE (exploded view part by part), GLITCH (blocks jump in steps and flash cyan / magenta / white), SLICE (horizontal slices shear), BURST, SWELL; round 5, random and any length: POPCORN (balls pop out at random moments and drop back), SWARM (a flock circling the subject on noisy paths), SCRAMBLE (balls swap places with random others: the colours shuffle), CHAOS (a drifting noise current), CHUNKS (random chunks break off, tumble, hang, fly back), JITTER (random hops in steps), RAIN (rains into place in random order). `seed` = another random take. Timed inputs (Pop / Swarm / Chaos Time, Jitter Step, Wave Phase) are keyed per second (`fps`), so a long range runs the motion at the same pace instead of stretching it. `spacing=None` = the mode's own; `overrides={input: value}`, `keys={input: [(fraction of the range, value), ...]}`. The grid is frozen into the ball object's mesh (fast playback); the originals are hidden (`geofx.remove_ball_action(obj)` shows them) |
| `geofx.ball_wind(objs, preset='GUST'/'TAFFY_WIND'/'WHIRL'/'BREEZE'/'SHEAR', spacing=0.05, f0=1, f1=270, forward, subdivisions=2, seed=3, overrides=None, fps=24)` | (1.6) the objects as balls taken apart by the wind - a Simulation Zone (`geofx.ball_wind_group`): springs hold each ball to its place (Stiffness, Damping) while a wind field pulls on it (a front that sweeps across at a speed set from the subject's size and the preset's `cross` time, gusts, 4D-noise turbulence, a vortex for WHIRL, shear with height); once the front has reached a ball it lets go after Hold + a random part of Hold Spread seconds and gravity, drag, bounce and friction take over; the wind fades by End. GUST tears it off front to back, TAFFY_WIND streams it out like fraying taffy first, WHIRL lifts it into a spinning column that rains down in a ring, BREEZE peels it from the top down, SHEAR takes the top first. Plays from f0 (sets the scene start), does not loop; `overrides={input: value}` (Start / End in seconds from f0). Before rendering, step every frame once (`scene.frame_set(f)` for f0..f1) or bake it: a cold animation render shows the start state on every frame |
| `geofx.ball_points(objs, spacing, seed)`, `geofx.ball_motion_group(name, materials)`, `geofx.glitch_material()` | the frozen grid (attributes `kin_mi` material, `kin_part` part, `kin_pc` part centre); the motion group (Fall, Twist, Scatter, Grow, Swirl, Roll, Pull, Stretch, Stretch Random, Wave, Explode, Glitch, Slice, Popcorn, Swarm, Scramble, Chaos, Chunks, Jitter, Rain ... + Floor: balls never go below the floor; Glitch Color, Glitch Material); the glitch flash material |
| `geofx.fireflies(objs or box, count=220, wander, speed, size, rate, on, drift, color, strength)` | free-roaming blinking fireflies (attribute `kin_blink`), no swarm spheres; the glow material goes in through the group's Material input (spheres made in geometry nodes never get the object's material); resting flies are fully clear (BLENDED, no dither speckle) |
| `geofx.glow_shell(objs, color, strength=5, offset=0.035)` | soft halo: a pushed-out copy glowing at the silhouette, clear where it faces you |
| `geofx.joined_mesh(objs, name, max_faces)`, `geofx.key_input(obj, mod, name, [(f, v)])`, `GB` | helpers: joined world-space copy with materials; key a modifier input; a GN builder |

## looks - the kept looks
| call | does |
|---|---|
| `looks.LOOKS`, `looks.items()`, `looks.get(code)` | the looks kept in the review rounds (repeats retired): effect, pattern, params, timing as fractions of the range |
| `looks.apply('K02a', objs, f0, f1, forward)` | wrap + key one look on objs |

## surface - weathering layered over the machine's own materials (round 4)
| call | does |
|---|---|
| `surface.apply(objs, look, amount=1.0, snow_3d=True, with_icicles=True)` | `surface.LOOKS`: `sun_faded` (faded chalky paint + fine dust; tyres, tracks, black parts not faded), `dusty`, `oily` (oil in joints and low down, drips, rainbow film), `snowy` (snow on the tops, frost, 3D snow, icicles), `frosted`, `scorched` (fire damage from below), `cement` (mud_rise in cement colours + flat 3D cement splats + cement dust). Works on COPIES of the materials (`<name>.kin`); returns the objects it added |
| `surface.clear(objs)` | the original materials back; removes the 3D snow / icicles / splats and the unused copies |
| `surface.fade_paint(mat)`, `dust_film(mat, space)`, `oil_layer(mat, space)`, `snow_layer(mat, space, cover, frost)`, `scorch_layer(mat, space, level, height)` | the layers on one material (`space` = `surface.space_m(objs)`, a metre-scale empty at the machine) |
| `surface.snow_caps(objs, thickness=0.05)` | 3D snow lying on the up-facing surfaces: lumpy, bare patches, tapering to nothing within `Falloff` metres of each snowy area's edge (distance to the boundary edges, so it works on dense meshes too), settled straight down |
| `surface.icicles(objs, density=30, min_height, length=(0.03, 0.16), radius=0.008, min_down=0.85, clearance=0.04, max_faces=8000000)`, `surface.snow_floor()`, `surface.oil_floor(mat)` | icicles hanging from faces that point down (normal z below `-min_down`), on the full mesh, none where a ray down the icicle's length + `clearance` hits something (1.6; the Snow look uses density 70, min_down 0.8); snow ground; oil puddles with a rainbow film on a floor material |

## paint - machine paint jobs: the Sanctus car paint, refurbished (round 5)
| call | does |
|---|---|
| `paint.apply(objs, brand, finish='factory', roles=None, hide_logos=False, dust=True)` | repaint a machine in a brand's colours: its main paint (`primary`), second colour (`secondary`, e.g. JLG cream on the boom) and painted black parts (`dark`) found by `classify(objs)` (glass, lamps, rubber, metal, decals and safety colours are left alone; `roles={material: role}` overrides). Works on copies (`<material>.paint`); returns `{original name: paint material}` (each carries `kin_paint_brand` / `kin_paint_role`). `hide_logos=True` hides decal objects with a brand's logo or name |
| `paint.clear(objs)` | the original materials back, hidden logos shown again |
| `paint.BRANDS` | `kubota` (#DE5A1C), `cat` (#FFC300 + Cat black), `jlg` (#E2500F + cream #DCCA99), `deere_ce` (#FFDE00), `deere` (#367C2B + #FFDE00), `komatsu`, `hitachi`, `jcb`, `volvo`, `genie` (blue + grey); or a dict `{'primary': '#RRGGBB', 'secondary': ..., 'dark': ...}`. Cat, Deere and Kubota from published brand / paint-match values; JLG matched to the E400 model; the rest approximate - set Color1 on the paint group for an exact match |
| `paint.FINISHES` | `factory` (satin gloss, orange peel, clear coat), `fleet` (duller, a little faded, grime, dust, a few chips), `worn` (chalky, sun-faded, grime, chips along the edges to red-oxide primer and rusting steel) |
| `paint.paint_material(name, color, finish, space=None)`, `paint.machine_paint_group()` | one paint in any colour; `KIN_MachinePaint` = a copy of the Sanctus `car_paint` group (paint colour + facing-angle shade Color1 / Color2 / Blend, pigment grain, clear coat) with single-stage enamel roughness, orange peel, fade + chalk, crevice grime (AO) and edge chips (Bevel): the edge and grime terms are Cycles |
| `paint.hex_lin('#RRGGBB')`, `paint.lin_srgb(rgb)` | colour helpers |

## vegetation - real plants from your vegetation folder (round 4)
The library `library/Kinetic_Vegetation.blend` is built from your vegetation folder by
`_jobs/veg_lib.py` (the folder itself is only read). Objects: `VEG_Clump_01`..`08` (3D tussocks from Grass +
Collections, 0.2-0.95 m), `VEG_Blades` (blade cards, Grass.blend), `VEG_CardClump_Green` / `_Dry`, `VEG_Tuft`,
`VEG_LawnPatch` (Green Lawn, 2.1 m tile); collection `VEG_MudPatch` (Grass, Mud and Puddles scan); materials
`VEG_Grass3D` (green ramp), `_Dry`, `_Burnt`, `VEG_Ground_Grass004`, `VEG_Ground_Dirt038`, `VEG_Soil`; world
`VEG_World_Mondello`.
| call | does |
|---|---|
| `vegetation.around(objs, kinds=WILD, density=7, radius=None, wind=0.06, blades=0, forward, material=None, frames=90, fps=24, blade_tint='auto')` | grass on the ground round a subject: thick against it, thinner under it, in patches, fading out; the sway loops over `frames`; `blades` adds blade cards (green-tinted with the GREEN kinds, the photos' own gold otherwise, or `blade_tint='green'/'dry'/'natural'`); returns the scatter objects (instances: light) |
| `vegetation.on(objs, density=40, size=0.3, blades=90, space, control, blade_tint='green')` | green tussocks (`VEG_Clump_02`-`05`) and green blade cards sprouting from the subject's tops, growing with the Overgrowth progress |
| `vegetation.ground(center, radius, instances, ...)`, `vegetation.scatter(obj, instances, ...)` | the scatter on a new disc / on any ground object (Max Density, patches, Hug / Under the machine footprint, Edge Fade, Wind, Gust Scale, Wind Direction) |
| `vegetation.load(names)`, `collection(names, name, material=None)`, `material(name)`, `load_data(...)`, `available()` | append from the library; a hidden collection to scatter (optionally all in one material, e.g. `VEG_Grass3D_Dry`); `GREEN`, `WILD`, `DRY` name sets |
| `vegetation.tinted(name='VEG_Blades', tint='green', keep=0.15)`, `blade_collection(name, tint=None)`, `CARD_TINTS` | the Grass.blend blade cards are golden photos: a copy whose materials run the photo's light and shade through a colour ramp (`green` fresh grass, `dry` straw), keeping `keep` of the photo colour; made once and reused; `blade_collection` = a hidden scatter collection of them |

Wind sway (1.4.1 fix): each plant leans from its own root (Rotate Instances, Pivot Point = Position). In 1.4.0 the
pivot was the ground's origin, so with any wind the far plants rose into the air and the near ones sank under the
floor (up to +-3 m at Wind 0.3, radius 12); `scatter_group()` repairs an old group (`kin_v` 1) in place, so files made
with 1.4.0 are fixed the next time a vegetation call runs. Check: `_jobs/test_wind_pivot.py` (instance heights stay 0).

## motion - objects, rigs, lights
| call | does |
|---|---|
| `motion.pivot_for(objs)` | `KIN_Pivot` at the bottom centre; top-level objects parented (one handle for a machine) |
| `motion.turntable(obj, f0, f1, turns=1, axis='Z', loop=True)` | seamless turntable |
| `motion.spin`, `bob`, `swing`, `pulse`, `pop_in`, `pop_out`, `drop_in`, `slide_in`, `shake`, `showcase_float` | simple motions |
| `motion.key_prop(obj, prop, v0, v1, f0, f1, preset)` | rig controls: `E400_Root` tower / main / jib / tele / swing / roll; SCL `SCL_Pose` lift / tilt |
| `motion.new_light`, `light_flicker`, `light_pulse`, `light_strobe`, `beacon_rotate`, `light_fade`, `light_color_cycle` | light animation (`light_strobe` flashes on the same frames as the fx `strobe` lens with `Phase = -Rate/24`) |
| `motion.light_palette_cycle(light, colors_or_name, period=90, f0=1, phase=0, hold=0)` | seamless loop through a palette; `motion.PALETTES`: sunset, ocean, machine, cyber, fire, police, aurora, ice. `phase=0.5` on a second light = two-tone |
| `motion.beacon_rig(loc, lens_obj=None, size=0.12, mast=0, energy=500, beams=2, rpm=60, cone=30, tilt=32, colors=None, blend=0.3)` | a working rotating beacon: spots on a spinning holder + a lens glowing in step; `colors` = one colour per beam (red / blue twin beams) |
| `motion.haze(objs, density=0.02, anisotropy=0.4, only=spots)` | thin haze box so beams show (EEVEE volumetrics) |
| `motion.beacon_rig(..., spill=0.25)` | spill < 1 cuts the light the beams throw on surfaces (diffuse / specular factors) but keeps them in the haze |
| `motion.strobe_beacon(loc, color, size, mast, energy=260, pattern='quad'/'triple'/'double'/'single', period=24, f0, f1)` | compact LED strobe beacon: bursts of flashes, lens + point light keyed in step |
| `motion.work_light(lens_objs, direction, energy=520, cone=75, tilt=22, on=14, flicker=True)` | a lamp mesh becomes a working LED work light: emissive lens, spot flooding along `direction`, LED double-start |

## sanctus - smart layers over your own materials
| call | does |
|---|---|
| `sanctus.smart_stack(mat, modules or 'worn'/'dusty'/'crevice_rust'/'grime', space=None)` | Sanctus smart modules chained between the material's own colour / metallic / roughness / normal and its Principled BSDF (paint, coat, IOR stay). Cycles. 'worn' = edge wear, fine scratches (`sanctus.SCRATCHES`, loaded by catalog id: its stem is shared with a texture tool), dirt, dust, grunge |
| `sanctus.upstream_principled(node_tree)`, `sanctus.output_node(node_tree)` | the Principled BSDFs feeding the active output; the active output |

## preview - stage, machines, renders
| call | does |
|---|---|
| `preview.MACHINES` | E400AJPN, SCL1000, KX033, JLG450AJ: blend path, collection, forward, paint / hero / light materials, beacon, `lamp_view` |
| `preview.reset()`, `preview.load_machine(key)` | empty scene; append the machine (source file never written) |
| `preview.props_machine(objs, label='Props')` | wrap a set of props as a "machine" (box, stage, camera fit) |
| `preview.Machine(coll)` / `Machine.from_objects(objs)` | machine frame, box, `to_world`, `materials()` |
| `preview.build_stage(M)`, `dim_stage(f)`, `stage_reflections(factor=6)` | review stage; dimmer for emissive effects; brighter reflections so metal is not black |
| `preview.preview_orbit(M)` | the standard slow 32 -> 58 deg drift that frames an effect |
| `preview.bloom(strength=0.6, threshold=1.0, size=0.55)` | compositor glare (Bloom) for emissive effects (5.x compositor node group) |
| `preview.render_setup(note, res, samples, frames, motion_blur, engine)` | EEVEE 1280x720 12 samples AgX MHC MP4 + stamp (Cycles: 640x360, 10 samples) |
| `preview.render_mp4(path)`, `render_still(path, frame)` | renders |

## UI (Sidebar > Kinetic), v1.6.0
Kinetic (frames, timing preset, whole collection, front axis) >
**Material FX** (effect + **Pattern**, target materials, progress keys, Apply / Remove, Progress and Wet sliders,
**Kept looks** one click, **3D growth**: moss / grass / mud clumps / mud splashes / water droplets, **Crevice**) >
**Effect Settings** (every colour and slider of each applied effect, shared by all its materials; Mud Rise has **Crack
Sharpness**, **Crack Flat**, **Crack Edge**, **Crack Amount**) > **Paint Jobs** (brand colour or Custom, finish, hide brand logos; Paint the Machine / Clear) > **Surface Looks**
(sun-faded, dusty, oily, snowy, frosted, scorched, cement; Amount; 3D snow + icicles; Clear brings the original
materials back) > **Vegetation** (wild / green / dry grass from your library: **Grass Round the Subject**, **Grass on
the Subject**; Density, Blades, Radius, Wind) > **Light FX** (flicker, pulse, strobe, spin, fade, colour cycle;
**colour palettes** on the selected lights; **Add Rotating Beacon** + Haze + **Spill**; **Add Strobe Beacon**;
**Selected Lamp = Work Light**) > **Weather & Sky** (rain box + soak + lightning; **Rain Splashes on the Subject** with
**Flat, large surfaces only** (Min area, Flatness); **Rain Ignores the Lights**; **Add Ground Mist** (Density, Height);
Sanctus sky with a matching sun, or a **Full day loop**, **Cloud detail**; mud ground on the active plane or **Add Mud
Ground** (displaced, tyre / crawler ruts); **Rain on Surfaces**: drizzle / steady / downpour coat + puddles) >
**Geometry FX** (**Ball Action**: 25 modes incl. the random ones and the wind simulations (gust, taffy, whirlwind,
breeze, shear), **Seed**, **Random stretch**; **Fireflies**; **Glow
shell**) > Object Motion (+ rig / custom property) >
Sanctus Library (load by stem + preset; Time / Key / Step the active material's inputs; **Wear layers** on the paint)
> Preview.
No camera panel: camera shots belong to the camera-shot skill.
