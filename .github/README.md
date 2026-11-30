<!-- The About page: GitHub shows this on the repository's front page. The user manual is ../README.md. -->

<p align="center">
  <img src="about/logo.png" width="170" alt="Mixxer logo">
</p>

<h1 align="center">Mixxer</h1>

<p align="center"><b>Drop a song in get a 3D audio visualizer.</b><br>Blender 5.2, rebuilt for one job.</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="about/blender/blender_logo_no_socket_white.png">
    <img src="about/blender/blender_logo_no_socket_black.png" width="150" alt="Blender logo">
  </picture>
  <br>
  <sub>Built on Blender. <b>Mixxer is not an official Blender project</b> and is not affiliated with or endorsed by the
  Blender Foundation. Blender is a registered trademark of the Blender Foundation.</sub>
</p>

> **Mac only** (Apple Metal). Windows and Linux builds are planned for future releases.
>
> **Open source** ([GPL-3.0](../LICENSE)).

## How it works

Drop a song in. In one go, Mixxer:

- **splits it into stems** (drums, bass, vocals and more),
- **finds the BPM, bars and sections**, and syncs camera spins or movements to the bpm (180 rotations every bar),
- **builds a 3D visualizer that reacts to the audio**: kick, snare, hats, bass and vocals can each drive motion, light and effects,

A copy built from this code installs the stem splitter and the beat tracker with one click the first time (about
430 MB).

Then try any of **hundreds of presets**, each a whole scene in one click. Fine-tuning and editing are easy in the **Studio**
panel: your stems as tracks, a mixer, and camera cuts laid out on the bars. 


## Screenshots

**The main view.** The visualizer, with the preset gallery beside it.

<img src="about/mixxer-tab.jpg" alt="Mixxer's main view: a red cable tunnel, with the song buttons and the preset gallery on the right">

**The Studio.** Stems as tracks, the mixer, and cameras on the bars.

<img src="about/studio.jpg" alt="The Studio panel: tempo and key at the top, camera and stem tracks, the mixer, a monitor and the camera library">

**Preset Settings.** Colours, effects and motion, with speeds set in beats and bars.

<p align="center">
  <img src="about/preset-settings.jpg" width="360" alt="Preset Settings: hue, saturation and glow sliders, accent colours and effect controls">
</p>

## Preset Examples

Two-second loops from the app's own preset gallery.

<table>
  <tr>
    <td align="center"><img src="about/loops/cable-throat.gif" width="260" alt="Cable Throat"><br>Cable Throat<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
    <td align="center"><img src="about/loops/contour-city.gif" width="260" alt="Contour City"><br>Contour City<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
    <td align="center"><img src="about/loops/isoline-tunnel.gif" width="260" alt="Isoline Tunnel"><br>Isoline Tunnel<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/fractal-field.gif" width="260" alt="Fractal Field"><br>Fractal Field<br><sub><a href="https://www.youtube.com/@BadNormals">Bad Normals</a></sub></td>
    <td align="center"><img src="about/loops/hologram-loop.gif" width="260" alt="Hologram Loop"><br>Hologram Loop<br><sub><a href="https://www.youtube.com/@BadNormals">Bad Normals</a></sub></td>
    <td align="center"><img src="about/loops/glitch-grid.gif" width="260" alt="Glitch Grid"><br>Glitch Grid<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/static-panels.gif" width="260" alt="Static Panels"><br>Static Panels<br><sub>Modular</sub></td>
    <td align="center"><img src="about/loops/isoline-canyon.gif" width="260" alt="Isoline Canyon"><br>Isoline Canyon<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
    <td align="center"><img src="about/loops/core-bloom-dither.gif" width="260" alt="Core Bloom Dither"><br>Core Bloom Dither<br><sub><a href="https://www.youtube.com/@TheDucky3D">Ducky 3D</a></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/corona-burst.gif" width="260" alt="Corona Burst"><br>Corona Burst<br><sub><a href="https://www.youtube.com/@IagoMotaVFX">Iago Mota</a></sub></td>
    <td align="center"><img src="about/loops/music-rings.gif" width="260" alt="Music Rings"><br>Music Rings<br><sub><a href="https://www.youtube.com/@mtranimation">MTR Animation</a></sub></td>
    <td align="center"><img src="about/loops/pixel-sort-hand.gif" width="260" alt="Pixel Sort Hand"><br>Pixel Sort Hand<br><sub><a href="https://www.youtube.com/@BadNormals">Bad Normals</a></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/flash-flight.gif" width="260" alt="Flash Flight"><br>Flash Flight<br><sub><a href="https://www.youtube.com/@mtranimation">MTR Animation</a></sub></td>
    <td align="center"><img src="about/loops/overcast-clouds.gif" width="260" alt="Overcast Clouds"><br>Overcast Clouds<br><sub><a href="https://www.youtube.com/@mtranimation">MTR Animation</a></sub></td>
    <td align="center"><img src="about/loops/eye-diagram.gif" width="260" alt="Eye Diagram"><br>Eye Diagram<br><sub>Modular</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/strip-chart.gif" width="260" alt="Strip Chart"><br>Strip Chart<br><sub>Modular</sub></td>
    <td align="center"><img src="about/loops/rule-30.gif" width="260" alt="Rule 30"><br>Rule 30<br><sub>Modular</sub></td>
    <td align="center"><img src="about/loops/nixie-spectrum.gif" width="260" alt="Nixie Spectrum"><br>Nixie Spectrum<br><sub>FX Playlist*</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/gyroid.gif" width="260" alt="Gyroid"><br>Gyroid<br><sub>FX Playlist*</sub></td>
    <td align="center"><img src="about/loops/veil.gif" width="260" alt="Veil"><br>Veil<br><sub>FX Playlist*</sub></td>
    <td align="center"><img src="about/loops/sierpinski.gif" width="260" alt="Sierpinski"><br>Sierpinski<br><sub>FX Playlist*</sub></td>
  </tr>
</table>

<sub>* Nixie Spectrum, Gyroid, Veil and Sierpinski come with the FX Playlist pack, which isn't part of this repository,
so a copy built from GitHub doesn't include them.</sub>

## Demo song

[`Demo/Wraith - wo1fs (early demo).wav`](../Demo/Wraith%20-%20wo1fs%20%28early%20demo%29.wav) early demo song I made awhile back. 174 BPM

## License

Mixxer's code is free software under the [GNU General Public License, version 3 or later](../LICENSE): use it, change
it and share it, and keep what you share under the same license. The demo song and the logos are not covered by it,
and bundled third-party pieces keep their own licenses: see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Credits

Built on [Blender](https://www.blender.org).
The name under each loop is the artist the preset comes from, linked to their YouTube channel; Modular is Mixxer's own
set, and FX Playlist the pack noted under the loops. Stems are split with
[Demucs](https://github.com/facebookresearch/demucs) and beats are checked with
[Beat This!](https://github.com/CPJKU/beat_this).

The full manual is in [README.md](../README.md).
