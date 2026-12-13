# Opus Renderer V2

Kitchen 02  ·  Opus Interiores

Vertical Story   •   1080 × 1920   •   24 fps   •   15 seconds

The Blender project contains the geometry, camera and animation. The finished
film uses a separate C++17 CPU renderer. Blender's Render Animation command
uses its internal renderer and will give different materials and lighting.

<img src="docs/kitchen.png" width="320" alt="Completed kitchen with illuminated oak cabinetry, glass doors and sage backsplash">

## Render the film
Use a Linux x86-64 machine with g++, OpenMP, Embree 4 (libembree4.so.4),
FFmpeg with libx264 and AAC, and Python 3 with Pillow. Allow about 3 GB
of working disk space. From the repository root run

    bash start.sh
    python3 encode.py

The first command builds the renderer and shutter pass and creates PPMs.
The second writes Opus-Kitchen-V2.mp4 and the matching Opus-Kitchen-V2.png
before the closing push-in. The WAV and binary scene are included. No
photographs or network assets are needed to render the film.

## Edit the scene
scene.py generates the scene, animation and renderer cache. To change the
project, edit that script and run the following before rebuilding the film

    blender -b -P scene.py

Tested with Blender 4.3.2. This overwrites both Opus-Kitchen.blend and k.bin.
Keep a copy of any hand edits. Edits made directly in the Blender UI do not
automatically update the custom renderer cache. The optional score.py uses
NumPy and SciPy to rebuild Score.wav.

## Rendering notes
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

## Check a single frame

    mkdir -p frames
    bash compile
    OMP_NUM_THREADS=9 ./render 1080 14 191

This produces frames/191.ppm with 14 ambient visibility rays per eligible
pixel. For other frame numbers, use the zero-based index. The shutter pass
is configured for 1080 × 1920.
