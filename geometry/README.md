# Build and review a room with Bob

Attach photos or drawings of the same room and ask ChatGPT to follow the [modeling guide](modeling.txt). ChatGPT interprets the images, writes the Bob model and matches the cameras to the references. By default, ChatGPT returns only `scene.glb` and keeps the editable project local. One photo is enough to start. Record any assumptions about depth and hidden surfaces.

![Kitchen 01 rendered in clay with Bob and Embree](kitchen-bob.jpg)

## Install Bob

GLB export uses Python 3.10 or later, NumPy, Pillow and Bob. The binary below targets Linux x86-64.

Work from the repository root. If the [tested Bob build](https://github.com/Bndrwe/bob/tree/4ce71b69ac513e14a93a383d2e23d03ce86464af) is already on your PATH, skip to [Model a room](#model-a-room). Otherwise, download it and verify the checksum before running it.

```bash
mkdir -p projects/tools
curl -fsSL https://raw.githubusercontent.com/Bndrwe/bob/4ce71b69ac513e14a93a383d2e23d03ce86464af/dist/bob-linux-x86_64 -o projects/tools/bob
echo '314380055aa57f208f1f69f9098f605eff965af716105d1780739c238f95b9fc  projects/tools/bob' | sha256sum -c - && chmod +x projects/tools/bob
export BOB="$PWD/projects/tools/bob"
```

## Model a room

Keep a local [furniture inventory](furniture.md) and inspect the original images before modeling. Numerical camera fitting uses SciPy. Reserve batch crops and reports for an explicit review or evaluation.

1. Save the originals in `projects/room/`, which Git ignores. Adapt [example-bob.json](example-bob.json) as `project.json` there. Start with [example.pipe](example.pipe) and set `pipe` to the local script name. Keep `scene` and `detail` in the JSON. Use `"detail": ""` if no board is planned. File paths are relative to the JSON.
2. List only the supplied references, including at least one overall `view`. Give each a `type`. Each `view` and `plan` needs its own camera. A `detail` or `finish` stays in the inventory for visual reference. Use square-pixel PNG, JPEG or WebP files. For a PDF, keep the original and use a local PNG with the dimensions visible as input.
3. Write one self-contained static script in meters with Z up. Run `"${BOB:-bob}" spec` for the syntax. Give each solid a unique name based on its module and part. Prefix helpers with `_`. Scout reserves the name `Glazing`. List glass panes by name in `glass_parts` so Scout can toggle them. Use `[]` if there are none.
4. Set up cameras in `project.json`. Use `CAM_REF_01`, `CAM_REF_02` and so on for reference views and `CAM_PLAN_01` onward for floor plans. Remove unused cameras, including the four board cameras, from the example.

| Camera field | How to set it |
| --- | --- |
| `eye`, `target` | Give both points in world coordinates, in meters. |
| `lens` or `ortho` | Choose a focal length in mm on a 36 mm horizontal sensor or an orthographic width in meters. |
| `shift` | Move the center of the crop right and up, in fractions of the image width. |
| `near` | Set the clipping distance along the optical axis in meters. For a plan, point an orthographic camera straight down and clip through the ceiling. |
| `up` | Set which direction points to the top of the image. Use this to rotate a plan. |

### Prepare finishes while modeling

When finishes matter, record the source image, solid names, scale and orientation in the local furniture inventory. Use separate solids for different finishes. Keep confirmed product names separate from estimates. Prefer a supplied swatch. For a clean, front-facing reference, use an optional `box` in [base-color maps](#base-color-maps-in-a-bob-glb) to embed only the chosen pixels during export.

| Surface | What to preserve |
| --- | --- |
| MDF | For a solid color use a plain material. For patterned panels check the grain on fronts, end panels and edges. Rotate the same swatch where needed. |
| Stone | Use a broad sample showing the vein direction. Record slab joints and model the edge. Separate solids restart the map, so check continuity at returns. |
| Tile or cladding | Measure a complete repeat, including one grout interval. Align the pattern with the observed layout and avoid counting modeled joints twice. |

Set the Bob color to white, e.g. `mat("white",color=(1,1,1))`, to preserve the swatch RGB. Keep shadows, hardware, reflections and labels out of the sample. The crop repeats as supplied and retains any lighting or perspective. If no clean sample exists, estimate a color and record the uncertainty. A photo alone cannot establish an exact catalog finish.

### Export the GLB

```bash
python3 geometry/export_glb.py projects/room/project.json --out projects/room/scene.glb
```

The exporter verifies that each solid is closed and has positive volume. It embeds the reference and plan cameras without rendering. Choose a new filename for each revision. Keep the inputs local and deliver only the GLB. Stop here unless the user requests a review, evaluation or another output.

### Base-color maps in a Bob GLB

To inspect a finish at scale, add an optional `base_color_maps` object to the Bob project before export. Use exact solid names from the pipe. For example, two doors can share one image.

```json
{
  "base_color_maps": {
    "left":  {"file": "wood.png", "size_m": [0.30, 0.30]},
    "right": {"file": "wood.png", "size_m": [0.30, 0.30], "rotation_deg": 90},
    "counter": {"file": "finishes.png", "box": [40, 80, 840, 480], "size_m": [1.20, 0.60]},
    "backsplash": {"file": "finishes.png", "box": [40, 520, 440, 920], "size_m": [0.30, 0.30]}
  }
}
```

- Use an authorized still PNG or JPEG in the project directory or its subdirectories, at most 4,096 pixels per side. Use relative paths. The exporter applies EXIF orientation, drops alpha and metadata, and embeds one RGB PNG per resolved path and crop. No image URL or path is included.
- Optional `box` uses integer pixels in the upright source image, ordered left, top, right, bottom with right and bottom exclusive. A crop also accepts still WebP. Only the selected area goes into the GLB. Omit `box` only for a whole swatch. Reusing a crop at different rotations or scales shares one image.
- `size_m` gives the physical width and height of one repeat in metres. Set both values above zero. `rotation_deg` defaults to zero. Positive angles rotate the image clockwise as viewed from outside the face. The texture repeats from the top left of the projected part bounds.
- Mapping uses a box projection on the dominant project axis of each triangle. On a front facing −Y, U runs along +X and V along −Z. On the top, U runs along +X and V along −Y. This works best for axis-aligned panels. Curved, beveled and angled surfaces can show seams or stretching. There is no custom UV unwrap.
- glTF multiplies base color by the Bob material's color factor. Use white for untinted maps. Other material properties remain unchanged. Keep `glass_parts` out of the mapping. Unknown and glass part names fail the export.
- Each mapped mesh gains `TEXCOORD_0` (eight bytes per vertex) and a PBR `baseColorTexture`. Unmapped parts keep their original materials. Without maps the exporter takes its original path. Changing a map changes the GLB's ID. Re-export Scout cameras for that revision.

| Path | Result |
| --- | --- |
| glTF 2.0 viewer with PBR support | Embedded color maps, tested in Chrome with Three.js GLTFLoader. |
| Scout Web in this repository | The loader strips images for clay inspection. Camera selection and glazing remain available. |
| Native clay and V2 | Clay reads geometry. All three static V2 modes sample embedded color maps unless a palette override replaces the finish. |

Generate a reproducible control using a new directory and run the export tests from the repository root.

```bash
python3 geometry/test_textures.py --control projects/texture-control
python3 -m unittest discover -s geometry -p test_textures.py
```

Open `projects/texture-control/textured.glb` at `CAM_REF_01`. The left door has vertical stripes and the right door has horizontal stripes. The blue drawer has no map. The glass pane sits above both doors. The control used 7,580 bytes for `plain.glb` and 8,944 bytes for `textured.glb` (+1,364 bytes, 18.0%) with one shared 96 × 96 PNG. Actual size depends on the compressed maps and vertex count. Keep the final file within the viewer's limit (100 MB for Scout Web).

## Full clay review

For a requested review, install g++ with OpenMP, Embree 4 (`libembree4.so.4`), ImageMagick, Bash and Fontconfig. Add `CAM_FRONT` (2004 × 1002) and `CAM_LEFT`, `CAM_RIGHT`, `CAM_DETAIL` (1000 × 752 each) to `project.json`. Set `detail` to the board caption.

Check the inventory first. Review the main volumes in `r01`, then adjust the model and check the details in `r02`.

```bash
python3 geometry/review.py projects/room/project.json --check
python3 geometry/review.py projects/room/project.json --out projects/room/r01
python3 geometry/review.py projects/room/project.json --out projects/room/r02
```

The review uses Bob's frame-zero pose and ignores the script's lights and camera. It writes `scene.pipe`, `scene.glb`, `cameras.json`, `solids.json`, four PNG views and `board.png`. Each `comparison_ref_*.png` or `comparison_plan_*.png` shows the original, the clay view and a 50% overlay. Keep `project.json` and the original references with the source script.

A solid passes when it is closed and has positive volume. Check clearances, collisions and fabrication dimensions separately. Open the GLB in [Scout Web](../scout/README.md#public-viewer) to inspect the room and toggle the glass panes.

## Run the kitchen demo

[Install Bob](#install-bob) and the [clay review tools](#full-clay-review). The demo runs without a display, GPU or Blender.

```bash
python3 geometry/review.py --demo --out projects/demo/bob
```

The [demo scene](demo/kitchen.pipe) reproduces the final pose of the V1 kitchen. Each numeric suffix identifies a part in the original cache. The scene has 2,097 visible objects, including 672 boxes. Leaves, vases, tubes and turned parts use approximate shapes or end caps. Compare the board with the [Workbench version](kitchen-clay.jpg). Both use the same [four cameras](demo/cameras.json), with different lighting.

## Render with V2

Once you have the GLB, you can render it without Bob or Blender. V2 needs Python, NumPy, Pillow, g++ with OpenMP and Embree 4. It builds the scene once per batch and releases it after the last shot.

```bash
python3 geometry/render_v2.py projects/demo/bob/scene.glb --materials geometry/demo/finishes.json --out projects/demo/v2
```

Choose a new or empty directory. It will contain one PNG per camera and a `manifest.json` with the GLB ID, part and triangle counts and image list. Reference views and plans come first, followed by any embedded board views. Use `--shot 2` for the second camera. The defaults are 1,920 pixels on the long edge and up to 14 lighting samples per point. For a quick check, try `--size 640 --samples 4`.

### Opus Apresentações input

Use `--pipeline opus-apresentacoes` for the [presentation pipeline](https://github.com/holive/opus-apresentacoes). It selects `viewport` by default for both stills and panoramas. The [panorama workflow](https://github.com/holive/opus-apresentacoes/blob/master/docs/adr/0006-myarchitectai-360.md) uses the flat image as input for a separate photorealistic rendering step. This command only generates the local input.

```bash
python3 geometry/render_v2.py projects/room/scene.glb --pipeline opus-apresentacoes --panorama --shot 1 --out projects/room/api-input
```

An explicit `--quality` wins. Without a pipeline, the default remains `realistic`. The manifest records the pipeline when supplied and the effective quality.

### Lighting and quality

The standalone default `--quality realistic` simulates daylight and approximates one diffuse bounce with color transfer. V2 computes soft shadows, reflections, GGX highlights and glass refraction. It uses the 32 largest emissive surfaces as approximate local lights and traces one reflection and up to eight transparent interfaces.

- `--daylight 0.72 -0.49 0.24` gives the default XYZ direction from the scene toward the light. Adjust it to suit the windows. The vector must be nonzero.
- `--samples 24` starts with 12 samples and refines edges and unevenly lit areas up to 24. Adaptive sampling starts at 8 samples. Use `--uniform` to spend the full budget on every diffuse surface.
- `--quality studio` uses the original studio lighting and ignores the daylight direction.

- `--quality viewport` draws visible contours with 16 coverage samples per pixel, flat material colors and straight-through tinted glass. It skips shadows and film effects. Only explicit mirrors trace reflections. Lighting sample counts and daylight direction have no effect.
- Viewport options include `--edge-width 1` (0–3 pixels), `--face-contrast 0.12` (0–1, zero for identical face tones) and `--background '#3e3e3e'`.
- Static V2 accepts Bob's embedded opaque RGB PNG/JPEG maps with packed float TEXCOORD_0 and default repeat sampling, up to 32 megapixels in total. A palette override replaces the entire finish for that part. Check `texturedParts` in the manifest. When a map exceeds the remaining 32 MP budget, studio and realistic use the base material for that part and list it in `textureBudgetFallback`. Viewport retains its strict size check.

[Local Scout preview](../scout/README.md#local-v2-preview) keeps the scene in memory as you move the camera. To render saved shots, open the exact GLB in Scout Web and export its camera JSON.

```bash
python3 geometry/render_v2.py projects/room/scene.glb --scout projects/room/Cameras.json --out projects/room/v2
```

The JSON replaces the embedded camera list. V2 checks the GLB ID and meter scale. If the GLB changes, export the cameras again. Hiding glass affects only the clay preview. Scout reads perspective lens shifts and near clipping within its control limits. For orthographic plans or camera roll, render the embedded GLB cameras directly.

### Finishes

Without `--materials`, V2 estimates finishes from Bob's color, metallic, roughness, emission and transmission values. All three modes skip script lights and the kitchen assembly animation. To override finishes, pass a project JSON file like this one.

```json
{
  "materials": {
    "oak": {"color": "#9d7050", "specular": 0.03, "finish": "wood"}
  },
  "parts": {"*_panel": "oak"}
}
```

Rules match GLB part names and accept `*` and `?` wildcards. The last matching rule wins. If a rule matches nothing, the render stops. Use `#RRGGBB` colors and a specular value from 0 to 1. Available finishes are `plain`, `wall`, `wood`, `wood_horizontal`, `stone`, `tile`, `reeded`, `glass`, `light`, `metal`, `sky`, `floor` and `mirror`. The [demo palette](demo/finishes.json) covers all 2,097 kitchen parts.

### Optional Promob screenshot preparation

For a full desktop screenshot, run this helper separately before modeling.

```bash
python3 geometry/promob_reference.py screenshot.png --out projects/room/reference01 --ocr
```

This writes a proposed crop to `viewport.png` and its original pixel bounds
(left, top, right exclusive, bottom exclusive) to `reference.json` in a new
directory. Omit `--ocr` to skip SciPy and Tesseract. With OCR enabled, review
the panel and footer readings (width, height, depth in mm) independently.
The footer may show catalog dimensions. Neither reading is applied automatically.

Check the crop before using it. If the frame is unclear, use the original or
crop it manually. Continue with the [normal modeling guide](modeling.txt)
and match the cameras to the chosen images. Use the same images for sampling.
This helper never changes the project, geometry or cameras.

### Mirrors in static V2

Give each reflective face its own flat, opaque mesh, separate from the frame and backing. Assign it by name in the palette. A plain metal, a glass pane and a part name alone never trigger the mirror shader. A mirror on a solid also reflects on its sides and back.

```json
{
  "materials": {
    "silver": {"finish": "mirror", "color": "#FFFFFF", "reflectivity": 0.92}
  },
  "parts": {"VanityMirror": "silver"}
}
```

Use `--materials palette.json` with the same camera and GLB as usual. The color is a multiplicative tint. Reflectivity scales linear reflected radiance from 0 to 1 (default 0.92). Use this field instead of `specular` for a mirror. In `color_match.py`, explicitly marked mirrors use the supplied tint (default white) and skip image sampling so the reflected room does not become the tint.

The reflected ray uses the triangle plane and can hit geometry behind the camera. Model the opposite wall and its contents. All three static modes support up to two mirror bounces. A third mirror returns a muted tint to bound facing mirrors. Secondary lighting in studio and realistic is approximate. No light transport through mirrors or caustics is simulated. The live Scout viewer is unchanged.

Check `mirrorParts` in the manifest. With a viewport mirror, each shot also reports `mirrorSamples` aggregated over all mirrors. A zero total means no mirror was visible. `background` counts samples that escaped the scene, including intended openings. `bounceLimit` counts samples that reached a third mirror. These are subpixel counts, not object or pixel counts. Check the scene before interpreting an empty reflection as a material error.

Run the native checks with `python3 geometry/test_mirrors.py`.

### Match finishes after modeling (experimental)

Start with a Bob GLB whose reference cameras already match the upright inputs.
The clay pass stays neutral. V2 applies a separate palette to named meshes.
This estimates displayed colors and generates procedural grain. It does not
recover the original texture map, relight a photograph or identify a catalog SKU.

Save a configuration beside the reference images. Pick a pattern per group
of parts that actually share a finish. Use an exact name to distinguish parts.

To preserve embedded maps when estimating the remaining finishes, add `--keep-maps` to the `color_match.py` command with `--glb` below. It excludes mapped solids from automatic sampling and writes exact part names for the other solids, even under a shared wildcard. Explicit mirrors still use their declared tint. Check `preservedMaps` in the report and `texturedParts` in the render manifest. Regenerate this palette after changing the scene. Without the flag, matching palette rules still replace the full finish. A hand-written V2 palette has the same precedence as before.

```json
{
  "views": {"CAM_REF_01": "front.png", "CAM_REF_02": "side.png"},
  "objects": {
    "Panel*": {"finish": "auto_wood"},
    "Drawer*": {"finish": "plain"},
    "Floor": {"finish": "wood_horizontal",
              "samples": [{"image": "front.png", "box": [120, 500, 260, 580]}]}
  }
}
```

```bash
python3 geometry/color_match.py projects/room/config.json --glb projects/room/scene.glb \
  --out projects/room/finishes.json --report projects/room/samples.json
python3 geometry/render_v2.py projects/room/scene.glb --materials projects/room/finishes.json \
  --shot 1 --panorama --out projects/room/360
```

Automatic sampling requires SciPy and the V2 toolchain. Embree finds the
first mesh at each reference pixel, at up to 2048 pixels on the long edge.
For each pattern and camera, the tool selects a visible square with the most
room around its center and trims its edges. Check the report for occlusions
missing from the model, UI overlays, reflections and small alignment errors.
Supply explicit samples to bypass automatic selection for a group. Boxes are
in original image pixels, left/top inclusive and right/bottom exclusive.
With all boxes provided, omit both `views` and `--glb`.

Each rectangle has equal weight in the channel-wise median. `auto_wood`
compares horizontal and vertical intensity changes in the image. It defaults
to vertical wood with a warning for ambiguous grain. Override it on oblique
surfaces. Material class and specular response are user-specified.

Use an interior perspective shot for a panorama. V2 keeps the eye and heading,
levels the horizon and renders 4096 × 2048 by default. Use an even `--size`
for smaller previews. Without `--shot` V2 processes every perspective view.
For 8K, explicitly pass `--size 8192` to V2 or `--width 8192` to `clay360.py`.
Keep the original GLB and use a matching Scout export to change the camera.

```bash
python3 geometry/test_promob_reference.py
python3 geometry/test_color_match.py
python3 geometry/test_material_prep.py
python3 geometry/test_panorama_v2.py
python3 geometry/test_clay360.py
```

## Performance

### Native rendering on Apple Silicon

For an existing GLB, use the Apple command line tools, ARM64 Python with NumPy and Pillow, and Homebrew libraries installed with `brew install embree libomp`. The build uses Apple Clang and Embree 4. Set `HOMEBREW_PREFIX` if your ARM installation is outside `/opt/homebrew`. The Linux Bob executable for exporting new models still needs a Linux environment.

```bash
python3 geometry/test_native_build.py
python3 geometry/test_panorama_v2.py
python3 geometry/test_clay360.py
OMP_NUM_THREADS=4 python3 geometry/render_v2.py scene.glb --shot 1 --size 4096 --panorama --samples 14 --quality realistic --out output-360
```

Use a matching Scout JSON with `--scout` for saved perspectives. Omitting `--shot` renders all cameras in a single invocation. Small differences between platforms are possible in ray intersections and shading.

The clay pass and V2 reuse compiled binaries. The cache holds binaries and their signatures under `$XDG_CACHE_HOME/clay-renderer` or `~/.cache/clay-renderer`. Models and images stay in the working directories. The cache entry expires when source files, build options or the tools used to compile them change. Keep the compiler installed. Set `CLAY_CACHE_DIR` to an absolute private path or use `CLAY_NO_CACHE=1` to recompile.

Run the first command on the baseline revision and the second after your change. Use the same machine, GLB and palette.

```bash
python3 geometry/benchmark_v2.py projects/demo/bob/scene.glb --materials geometry/demo/finishes.json --shot 2 > projects/base.json
python3 geometry/benchmark_v2.py projects/demo/bob/scene.glb --materials geometry/demo/finishes.json --shot 2 --against projects/base.json
```

The benchmark times the full command, reports the initial build separately and compares the median of three cached runs. It checks that each version produces identical PNGs across repeats. A slowdown above 20% fails by default. Use `--max-slowdown` to change the threshold. Omit `--shot` to measure the full batch.

## Compatibility and tests

With Blender 4.3.2, add `--save-blend` to a Bob review to export an editable static copy with the first view active. Selected panes use the material `Scout glass`. Keep the `.pipe` for parametric edits. For an existing Blender project, use the [Blender example](example.json) with `blend`, optional `frame` and `glass_materials`. Run `--demo --legacy` for the original kitchen in Workbench, which needs a working graphics context.

The review command still accepts the original Portuguese project format. New reviews use English filenames and camera names. Keep the exact GLB paired with each saved Scout export. Rebuilding a GLB can change its ID.

```bash
python3 -m unittest discover -s geometry -v
# Include Blender and the Scout loader (Node.js 22+).
(cd scout && npm ci)
CLAY_PARITY=1 python3 -m unittest discover -s geometry -v
```

The full suite rebuilds the [reference kitchen](fixtures/kitchen_reference.py), checks visible IDs and compares the six bounds of all 672 boxes within 0.01 mm. For every camera, more than 90% of strong Workbench edges must fall within three pixels of a clay edge, and more than 85% must match in the other direction. A 12-pixel shift tests whether the comparison catches misalignment.

Other tests reopen the cabinet in Blender, check glass visibility and overlays, and verify floor plan clipping. V2 tests locate colored markers in rendered images, check portrait framing and material overrides, and reject incompatible inputs. The [kitchen film](../docs/guide.md#kitchen-film) still uses the root `k.bin`.

### Incremental output for local galleries

Use `--incremental` with a Scout JSON containing only the pending views. The scene and acceleration structure are built once. The output directory receives `plan.json` before rendering. A single encoder overlaps PNG compression with rendering the next camera, publishing each PNG by atomic rename. Consumers can verify each completed PNG against the plan and keep it after a later failure. The final `manifest.json` appears only on success. Use a fresh output directory for each attempt. Without this option, directory publication remains atomic for the whole batch.
