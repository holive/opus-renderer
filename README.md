# Opus 3D

## 1 · Geometria com Bob

[Instruções e exemplo](geometry/README.md) · [Prompt para uma sessão nova](geometry/Opus-Geometria.txt)

> Use o módulo de geometria do repositório holive/opus-renderer, na branch de trabalho. Leia geometry/Opus-Geometria.txt e reconstrua o ambiente destes anexos. Entregue o .pipe editável, o GLB e a revisão em clay.

O ponto de partida são renders ou fotos de vários ângulos do mesmo ambiente, com planta baixa opcional. Uma vista também é aceita. Cada perspectiva recebe uma câmera de conferência. A prancha de apresentação sempre mostra a frente, os dois lados e um detalhe construtivo.

[![Exemplo da cozinha em clay](geometry/cozinha-bob.jpg)](geometry/README.md)

## 2 · Opus Scout

[Escolha de ângulos pelo navegador](scout/README.md) · [Prévia](scout/preview.jpg)

Abra o ambiente.glb da revisão Bob no Scout Web. Para o fluxo Blender, execute `bash scout/build.sh --kitchen` para gerar a cozinha em um HTML offline. Para outra cena, use `bash scout/build.sh projects/sala/ambiente.blend "Sala"`. O cliente pode devolver as câmeras em JSON. O importador cria uma cena vinculada no Blender para cada enquadramento. A cozinha original também aceita imagens estáticas pelo V1.

## 3 · Opus Renderer

O fluxo de vídeo abaixo é específico da cozinha original. Projetos novos passam primeiro pela revisão de geometria.

**V1 is the default for the kitchen Story.** Run from the repository root on Linux.

| Command | Output |
| --- | --- |
| `bash start.sh` or `bash start.sh v1` | Original 15-second V1 film with sound in `v1/` |
| `bash start.sh v1 --frame 359` | Single V1 frame at `v1/frames/359.png` |
| `bash start.sh v7` | Optional opening and closing stills in `.opus-v7/lab/` |
| `bash start.sh v2` then `python3 encode.py` | V2 film with the alternate ending |

## V1 · Original kitchen

The default builds the Blender scene, compiles the original C++ renderer,
renders 360 frames at 1080 × 1920, applies the shutter pass and encodes
both `v1/Opus-Kitchen-Story.mp4` and `v1/Opus-Kitchen-HEVC.mp4` at 24 fps.
No separate encoding command is needed. Single frames use zero-based
indices 0–359 and skip the shutter, audio and video encoding steps.

Use Blender 4.3.2, Python 3 with NumPy and SciPy, GCC with OpenMP, the
Embree 4 runtime (libembree4.so.4) and FFmpeg with libx264, libx265 and
AAC. Allow 6 GB of working space. Edit `v1/scene.py` for scene changes.
Each run regenerates `v1/Opus-Kitchen.blend` and `v1/k.bin`. Save any
manual Blender edits elsewhere. The root scene and cache belong to V2.

## V7 · Optional stills

The launcher extracts the local `origin/photo-v7` snapshot with Git and tar
into `.opus-v7/`. It falls back to a local `photo-v7` branch. This leaves
your current checkout in place. For a single-branch clone, fetch it first.

```bash
git fetch origin photo-v7:refs/remotes/origin/photo-v7
WIDTH=360 SPP=8 bash start.sh v7
```

Omit WIDTH and SPP for final settings. V7 uses Blender’s courtyard HDRI
and procedural oak by default. See the [V7 branch and setup notes](https://github.com/holive/opus-renderer/tree/photo-v7/v7)
for HDRI paths, an optional wood photograph and shading details. This
option renders two stills. The original V1 film stays in its own folder.

## V2 · Kitchen 02

Vertical Story   •   1080 × 1920   •   24 fps   •   15 seconds

The Blender project contains the geometry, camera and animation. The finished
film uses a separate C++17 CPU renderer. Blender's Render Animation command
uses its internal renderer and will give different materials and lighting.

<img src="docs/kitchen.png" width="320" alt="Completed kitchen with illuminated oak cabinetry, glass doors and sage backsplash">

### Render the V2 film
Use a Linux x86-64 machine with g++, OpenMP, Embree 4 (libembree4.so.4),
FFmpeg with libx264 and AAC, and Python 3 with Pillow. Allow about 3 GB
of working disk space. From the repository root run

    bash start.sh v2
    python3 encode.py

The first command builds the renderer and shutter pass and creates PPMs.
The second writes Opus-Kitchen-V2.mp4 and the matching Opus-Kitchen-V2.png
before the closing push-in. The WAV and binary scene are included. No
photographs or network assets are needed to render the film.

### Edit the V2 scene
scene.py generates the scene, animation and renderer cache. To change the
project, edit that script and run the following before rebuilding the film

    blender -b -P scene.py

Tested with Blender 4.3.2. This overwrites both Opus-Kitchen.blend and k.bin.
Keep a copy of any hand edits. Edits made directly in the Blender UI do not
automatically update the custom renderer cache. The optional score.py uses
NumPy and SciPy to rebuild Score.wav.

### V2 rendering notes
Material responses, daylight and warm light falloff are tuned to this room.
The shader combines Embree ray intersections, contact shadows and secondary
rays with approximate window and strip-light reflections. Some light shapes
and surface masks use this kitchen's coordinates. Adjust those in render.cpp
if you move the cabinetry or windows.

The direct cut ends the assembly with the display doors closed. Blender
frames 1–192 map to render indices 000–191. The shutter pass uses the motion
of the camera and individual groups. After the assembly settles, a 2160 ×
3840 render from the same camera resolves the fine edges. The edit holds
that image, then eases into a 4.4% crop for the finish. The reference image
was used only to judge the result.

### Check a single V2 frame

    mkdir -p frames
    bash compile
    OMP_NUM_THREADS=9 ./render 1080 14 191

This produces frames/191.ppm with 14 ambient visibility rays per eligible
pixel. For other frame numbers, use the zero-based index. The shutter pass
is configured for 1080 × 1920.
