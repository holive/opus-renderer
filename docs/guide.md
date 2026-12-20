# Reconstruction and rendering guide

[Back to the project](../README.md)

## Export a room

For a new Bob room, ChatGPT returns only `scene.glb`. The editable model, `project.json` and references stay local. Follow the [setup and modeling instructions](../geometry/README.md#install-bob), then run this from the repository root with a new output filename.

```bash
python3 geometry/export_glb.py projects/room/project.json --out projects/room/scene.glb
```

Open the GLB in [Scout Web](../scout/README.md#public-viewer) to inspect the room. Request a full clay review if you also want the comparisons and board below.

## Check the reconstruction

For a full review, use the files in the review directory.

1. Open `comparison_ref_01.png`. Compare the photo, the clay render and the 50% overlay. Look for double edges at corners, along the counter and around openings.
2. Check the front, left, right and detail views in `board.png`. Look for floating parts, overlaps and unexpected gaps.
3. Open `scene.glb` in [Scout Web](../scout/README.md#public-viewer) and move the camera to inspect anything the original photo hid.
4. Check each part in `solids.json`. To change the geometry, edit the `.pipe` file that `project.json` points to. Keep the project file and its references together.

## Run a review locally

ChatGPT interprets the photo, writes a `.pipe` model and sets up the cameras in `project.json`. The review command reads both files and runs `bob eval` to generate and check the geometry. The [clay pass](../geometry/clay.cpp) uses Embree to trace rays and highlight edges. It runs on the CPU without Blender.

### Check your installation

Follow the [demo setup instructions](../geometry/README.md#run-the-kitchen-demo). Run this command from the repository root. It uses the bundled demo kitchen, which differs from the kitchen in the [photo example](../README.md#one-kitchen-two-views).

```bash
python3 geometry/review.py --demo --out projects/demo/bob
```

### Review a new room

Follow the [modeling instructions](../geometry/README.md#model-a-room). Save `project.json`, the `.pipe` script and the photos in `projects/kitchen/`. Start with the [example JSON](../geometry/example-bob.json) and [cabinet model](../geometry/example.pipe). If you only have one photo, keep just that view in `references`. Check the file paths and include all four [board cameras](../geometry/README.md#full-clay-review).

```bash
python3 geometry/review.py projects/kitchen/project.json --check
python3 geometry/review.py projects/kitchen/project.json --out projects/kitchen/r01
```

Use the first command to catch missing or duplicate references. The second writes the GLB, images and a report on each solid. After an edit, use `r02` to keep the first review intact.

## After the clay review

V2 renders the final images with Embree. Compare the [daylight](bob-daylight.jpg) and [studio](bob-v2.jpg) versions of the same kitchen.

- [Render the GLB with materials and saved cameras](../geometry/README.md#render-with-v2)
- [Preview camera adjustments in Scout](../scout/README.md#local-v2-preview)
- [Build an offline viewer for a Blender scene](../scout/README.md#build-another-environment) and [import the shots](../scout/README.md#bring-shots-into-blender)
- [Measure performance](../geometry/README.md#performance) and [run regression tests](../geometry/README.md#compatibility-and-tests)

## Kitchen film

Kitchen 02 runs for 15 seconds at 24 fps in a 1080 × 1920 portrait frame.

<img src="kitchen.png" width="320" alt="Kitchen with illuminated cabinets, glass doors and green wall tiles">

The film uses the original kitchen animation and the root `k.bin` cache. Static scenes live separately in `projects/`. [Kitchen.blend](../Kitchen.blend) contains the geometry, cameras and animation. V2 supplies the film's lighting and materials.

### Render the film

Use Linux x86-64, g++, OpenMP, Embree 4 (`libembree4.so.4`), FFmpeg with libx264 and AAC, Python 3 and Pillow. Allow about 3 GB of working space. The repository includes the binary scene and soundtrack.

```bash
bash start.sh v2
python3 encode.py
```

The first command compiles V2, renders the PPM frames and applies the shutter pass. The second writes `Kitchen-V2.mp4` and `Kitchen-V2.png` to the repository root. The still shows the moment before the final camera push.

### Check a single frame

```bash
mkdir -p frames
bash compile
OMP_NUM_THREADS=9 ./render 1080 14 191
```

This writes `frames/191.ppm` with 14 occlusion rays per eligible pixel. Blender frames 1–192 correspond to V2 frames 000–191. The shutter pass uses camera and object group motion at 1080 × 1920. Once the kitchen is assembled, V2 renders a 2160 × 3840 still to preserve detail during the final 4.4% zoom.

### Edit the film scene

**Back up any manual edits first. This command overwrites both Kitchen.blend and k.bin.** Edits in Blender do not update the V2 cache. Change `scene.py` and regenerate both files with Blender 4.3.2.

```bash
blender -b -P scene.py
```

Some lights, reflections and masks depend on the positions of this kitchen's cabinets and windows. If you move them, check the corresponding calculations in `render.cpp`. To recreate `Score.wav`, run `score.py` with NumPy and SciPy installed.
