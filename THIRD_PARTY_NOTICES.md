# Third-party notices

Mixxer's own code is GPL-3.0-or-later (see `LICENSE`). It includes the work of others, listed here under their
own licenses.

## Code adapted into Mixxer

### `src/mixxer/sep/nets.py` (stem splitter networks): MIT

Adapted (inference only, without the training code) from:

| Project | Copyright line |
|---|---|
| [BS-RoFormer](https://github.com/lucidrains/BS-RoFormer) | Copyright (c) 2023 Phil Wang |
| [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training) | Copyright (c) 2024 Roman Solovyev (ZFTurbo) |
| [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator) | Copyright (c) 2023 karaokenerds |
| [MDX-Net](https://github.com/kuielab/mdx-net), KUIELab, where the TFC-TDF network comes from | Copyright (c) 2020 KINoAI |

Each of these is under the MIT License:

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### `src/mixxer/engine/bassnotes.py` (bass note detection): Apache-2.0

Parts follow [Basic Pitch](https://github.com/spotify/basic-pitch) by Spotify (`inference.py`, `note_creation.py`),
under the Apache License 2.0 (full text in `licenses/Apache-2.0.txt`). Changed for Mixxer: ported to plain numpy,
without SciPy or librosa. Basic Pitch's NOTICE file, as published:

```
Basic Pitch
Copyright 2022 Spotify AB

This product includes software developed at
Spotify AB (http://www.spotify.com/).

This product includes software from Librosa (ISC).
* Copyright (C) 2013--2017, librosa development team.

This product includes software from mir_eval (MIT)
* Copyright (C) 2014 Colin Raffel

This product includes software from numpy (BSD)
* Copyright (C) 2005-2022, NumPy Developers.

This product includes software from pretty-midi (MIT)
* Copyright (C) 2014 Colin Raffel

This product includes software from resampy (ISC)
* Copyright (C) 2016, Brian McFee

This product includes software from scipy (BSD)
* Copyright (C) 2001-2002 Enthought, Inc. 2003-2022, SciPy Developers

This product includes software from tensorflow (Apache 2.0)
* Copyright (C) 2019 Google, LLC <packages@tensorflow.org>

The tests for `basic-pitch` include audio files from the
Vocadito dataset liscened under Creative Commons
Attribution 4.0 International. The dataset can be found at:
https://zenodo.org/record/5578807#.YnRm5vPMKDU
```

## Bundled as they are

| What | Where | License |
|---|---|---|
| Python packages for the agent tools | `agent/mcp/server/site/` | Each package's own, in its `*.dist-info` folder |
| Blender Lab's MCP server and add-on | `agent/mcp/server/blmcp/`, `agent/mcp/blender_mcp_addon-1.0.3.zip` | GPL-3.0-or-later |
| The Blender Manual | `agent/mcp/server/blmcp/data/manual/` | CC BY-SA 4.0 or later (see its `copyright.rst`) |
| The Blender logo, unaltered, from Blender's logo kit | `.github/about/blender/` | A registered trademark of the Blender Foundation. Not covered by Mixxer's license |
