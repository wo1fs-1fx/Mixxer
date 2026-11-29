<!-- The About page: GitHub shows this on the repository's front page. The user manual is ../README.md. -->

<p align="center">
  <img src="about/logo.png" width="170" alt="Mixxer logo">
</p>

<h1 align="center">Mixxer</h1>

<p align="center"><b>Drop a song in, get a 3D audio visualizer out.</b><br>Blender 5.2, rebuilt for one job.</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="about/blender/blender_logo_no_socket_white.png">
    <img src="about/blender/blender_logo_no_socket_black.png" width="150" alt="Blender logo">
  </picture>
  <br>
  <sub>Built on Blender. <b>Mixxer is not an official Blender project</b> and is not affiliated with or endorsed by the
  Blender Foundation. Blender is a registered trademark of the Blender Foundation.</sub>
</p>

> **Mac only for now** (Apple silicon, M1 or later). Windows and Linux builds are planned for future releases.
>
> **Open source** ([GPL-3.0](../LICENSE)). Anyone can take the code and remix it.

## How it works

Drop a song in. In one go, Mixxer:

- **splits it into stems** (drums, bass, vocals and more),
- **finds the BPM, bars and sections**, and syncs rotations and camera moves to them,
- **builds a 3D visualizer that reacts to the audio**: kick, snare, hats, bass and vocals can each drive motion, light and effects.

A copy built from this code installs the stem splitter with one click the first time (about 350 MB).

Then try any of **hundreds of presets**, each a whole scene in one click. Fine-tuning and editing are easy in the **Studio**
panel: your stems as tracks, a mixer, and camera cuts laid out on the bars. Render to MP4, or to ProRes 4444 with a
transparent background.

## Screenshots

**The main view.** The visualizer, with the preset gallery beside it.

<img src="about/mixxer-tab.jpg" alt="Mixxer's main view: a red cable tunnel, with the song buttons and the preset gallery on the right">

**The Studio.** Stems as tracks, the mixer, and cameras on the bars.

<img src="about/studio.jpg" alt="The Studio panel: tempo and key at the top, camera and stem tracks, the mixer, a monitor and the camera library">

**Preset Settings.** Colours, effects and motion, with speeds set in beats and bars.

<p align="center">
  <img src="about/preset-settings.jpg" width="360" alt="Preset Settings: hue, saturation and glow sliders, accent colours and effect controls">
</p>

## Presets in motion

Two-second loops from the app's own preset gallery.

<table>
  <tr>
    <td align="center"><img src="about/loops/cable-throat.gif" width="260" alt="Cable Throat"><br>Cable Throat<br><sub>Ducky 3D</sub></td>
    <td align="center"><img src="about/loops/contour-city.gif" width="260" alt="Contour City"><br>Contour City<br><sub>Ducky 3D</sub></td>
    <td align="center"><img src="about/loops/isoline-tunnel.gif" width="260" alt="Isoline Tunnel"><br>Isoline Tunnel<br><sub>Ducky 3D</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/fractal-field.gif" width="260" alt="Fractal Field"><br>Fractal Field<br><sub>Bad Normals</sub></td>
    <td align="center"><img src="about/loops/hologram-loop.gif" width="260" alt="Hologram Loop"><br>Hologram Loop<br><sub>Bad Normals</sub></td>
    <td align="center"><img src="about/loops/glitch-grid.gif" width="260" alt="Glitch Grid"><br>Glitch Grid<br><sub>Ducky 3D</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/static-panels.gif" width="260" alt="Static Panels"><br>Static Panels<br><sub>Modular</sub></td>
    <td align="center"><img src="about/loops/isoline-canyon.gif" width="260" alt="Isoline Canyon"><br>Isoline Canyon<br><sub>Ducky 3D</sub></td>
    <td align="center"><img src="about/loops/core-bloom-dither.gif" width="260" alt="Core Bloom Dither"><br>Core Bloom Dither<br><sub>Ducky 3D</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/corona-burst.gif" width="260" alt="Corona Burst"><br>Corona Burst<br><sub>Iago Mota</sub></td>
    <td align="center"><img src="about/loops/music-rings.gif" width="260" alt="Music Rings"><br>Music Rings<br><sub>MTR Animation</sub></td>
    <td align="center"><img src="about/loops/pixel-sort-hand.gif" width="260" alt="Pixel Sort Hand"><br>Pixel Sort Hand<br><sub>Bad Normals</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="about/loops/flash-flight.gif" width="260" alt="Flash Flight"><br>Flash Flight<br><sub>MTR Animation</sub></td>
    <td align="center"><img src="about/loops/overcast-clouds.gif" width="260" alt="Overcast Clouds"><br>Overcast Clouds<br><sub>MTR Animation</sub></td>
  </tr>
</table>

## Demo song

[`Demo/Wraith - wo1fs (early demo).wav`](../Demo/Wraith%20-%20wo1fs%20%28early%20demo%29.wav) is an original by
wo1fs, at 174 BPM. It is the song in the screenshots above.

## License

Mixxer's code is free software under the [GNU General Public License, version 3 or later](../LICENSE): use it, change
it and share it, and keep what you share under the same license. The demo song and the logos are not covered by it,
and bundled third-party pieces keep their own licenses: see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Credits

Built on [Blender](https://www.blender.org).
The name under each loop is the artist or collection the preset comes from. Stems are split with
[Demucs](https://github.com/facebookresearch/demucs) and beats are checked with
[Beat This!](https://github.com/CPJKU/beat_this).

The full manual is in [README.md](../README.md).
