# Opus Renderer V7

[Render the V7 kitchen study](v7/README.md). This experimental still renderer has its own entry point. The V6 workflow below remains available.

# Opus Renderer V6

[Reproduce the Story endpoints, material tests and optional dome](photo/README.md). Use V6 for the original kitchen's stills. Keep V5 as the comparison baseline for other rooms. The standard animation workflow remains unchanged.

# Opus Renderer V3

Kitchen 03  ·  Opus Interiores

Vertical Story   •   1080 × 1920   •   24 fps   •   15 seconds

The Blender project contains the geometry, camera and animation. The finished
film uses a separate C++17 CPU renderer. Blender's Render Animation command
uses its internal renderer and will give different materials and lighting.

<img src="docs/kitchen-v3.png" width="320" alt="Completed kitchen with illuminated oak cabinetry, glass doors and sage backsplash">

## Render the film
Use a Linux x86-64 machine with g++, OpenMP, Embree 4 (libembree4.so.4),
FFmpeg with libx264 and AAC, and Python 3 with Pillow. Allow about 3 GB
of working disk space. From the repository root run

    bash start.sh

This builds both programs and writes Opus-Kitchen-V3.mp4 and the matching Opus-Kitchen-V3.png
before the closing push-in. The WAV and binary scene are included. No
photographs or network assets are needed to render the film.

## Compare the result

[Renderer changes, benchmark and attribution](docs/techniques.md) · [V2 frame](docs/kitchen.png) · [V3 frame](docs/kitchen-v3.png)

With NumPy and Pillow installed, run the tests from the repository root after building. The comparison command accepts your own aligned reference still.

    python3 test_pipeline.py
    python3 compare.py /path/to/reference.webp docs/kitchen-v3.png

The script defaults to the V2 frame as the baseline. It prints a region breakdown and writes metrics.json. The reference photo stays local. Use the completed view before the closing crop.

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
