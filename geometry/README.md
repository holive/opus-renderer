# Build and review a room with Bob

Attach photos or drawings of the same room and ask ChatGPT to follow the [modeling guide](modeling.txt). ChatGPT interprets the images, writes the Bob model and matches the cameras to the references. The review script checks the solids and renders the model. One photo is enough to start. Record any assumptions about depth and hidden surfaces.

![Kitchen 01 rendered in clay with Bob and Embree](kitchen-bob.jpg)

## Run the kitchen demo

Use Linux x86-64, Python 3.10 or later, NumPy, Pillow, g++ with OpenMP, Embree 4 (`libembree4.so.4`), ImageMagick, Bash and Fontconfig. The Embree clay pass adds contact shadows and edge highlights. It runs without a display, GPU or Blender.

Work from the repository root. If the [tested Bob build](https://github.com/Bndrwe/bob/tree/4ce71b69ac513e14a93a383d2e23d03ce86464af) is already on your PATH, skip to the last line. Otherwise, download it and verify the checksum before running it.

```bash
mkdir -p projects/tools
curl -fsSL https://raw.githubusercontent.com/Bndrwe/bob/4ce71b69ac513e14a93a383d2e23d03ce86464af/dist/bob-linux-x86_64 -o projects/tools/bob
echo '314380055aa57f208f1f69f9098f605eff965af716105d1780739c238f95b9fc  projects/tools/bob' | sha256sum -c - && chmod +x projects/tools/bob
export BOB="$PWD/projects/tools/bob"
python3 geometry/review.py --demo --out projects/demo/bob
```

The [demo scene](demo/kitchen.pipe) reproduces the final pose of the V1 kitchen. Each numeric suffix identifies a part in the original cache. The scene has 2,097 visible objects, including 672 boxes. Leaves, vases, tubes and turned parts use approximate shapes or end caps. Compare the board with the [Workbench version](kitchen-clay.jpg). Both use the same [four cameras](demo/cameras.json), with different lighting.

## Model a room

Start with the [per-piece inventory and camera checks](furniture.md). The new tools run alongside the existing review command. Numerical camera fitting uses SciPy. The core renderer and the furniture checks still run without SciPy.

1. Save the originals in `projects/room/`, which Git ignores. Copy [example-bob.json](example-bob.json) to `project.json` there and start with [example.pipe](example.pipe). Paths in the JSON are relative to its directory.
2. Give each reference a `type`. Each `view` and `plan` needs its own camera. A `detail` or `finish` stays in the inventory for visual reference. Use square-pixel PNG, JPEG or WebP files. For a PDF, keep the original and export a PNG that includes the dimensions.
3. Write one self-contained static script in meters with Z up. Run `"$BOB" spec` for the syntax. Give each solid a unique name based on its module and part. Prefix helpers with `_`. Scout reserves the name `Glazing`. In `glass_parts`, list the panes to hide on the board. They stay visible in the reference comparisons.
4. Set up cameras in `project.json`. Use `CAM_REF_01`, `CAM_REF_02` and so on for reference views and `CAM_PLAN_01` onward for floor plans. Each comparison uses the source image's aspect ratio. Add `CAM_FRONT` (2004 × 1002) and `CAM_LEFT`, `CAM_RIGHT`, `CAM_DETAIL` (1000 × 752 each) for the board.

| Camera field | How to set it |
| --- | --- |
| `eye`, `target` | Give both points in world coordinates, in meters. |
| `lens` or `ortho` | Choose a focal length in mm on a 36 mm horizontal sensor or an orthographic width in meters. |
| `shift` | Move the center of the crop right and up, in fractions of the image width. |
| `near` | Set the clipping distance along the optical axis in meters. For a plan, point an orthographic camera straight down and clip through the ceiling. |
| `up` | Set which direction points to the top of the image. Use this to rotate a plan. |

Check the inventory first. Review the main volumes in `r01`, then adjust the model and check the details in `r02`.

```bash
python3 geometry/review.py projects/room/project.json --check
python3 geometry/review.py projects/room/project.json --out projects/room/r01
python3 geometry/review.py projects/room/project.json --out projects/room/r02
```

The review uses Bob's frame-zero pose and ignores the script's lights and camera. It writes `scene.pipe`, `scene.glb`, `cameras.json`, `solids.json`, four PNG views and `board.png`. Each `comparison_ref_*.png` or `comparison_plan_*.png` shows the original, the clay view and a 50% overlay. Keep `project.json` and the original references with the source script.

A solid passes when it is closed and has positive volume. Check clearances, collisions and fabrication dimensions separately. Open the GLB in [Scout Web](../scout/README.md#public-viewer) to inspect the room and toggle the glass panes.

## Render with V2

Once you have the GLB, you can render it without Bob or Blender. V2 needs Python, NumPy, Pillow, g++ with OpenMP and Embree 4. It builds the scene once per batch and releases it after the last shot.

```bash
python3 geometry/render_v2.py projects/demo/bob/scene.glb --materials geometry/demo/finishes.json --out projects/demo/v2
```

Choose a new or empty directory. It will contain one PNG per camera and a `manifest.json` with the GLB ID, part and triangle counts and image list. The reference views and plans come first, followed by the four board views. Use `--shot 2` for the second camera. The defaults are 1,920 pixels on the long edge and up to 14 lighting samples per point. For a quick check, try `--size 640 --samples 4`.

### Lighting and quality

The default `--quality realistic` simulates daylight and approximates one diffuse bounce with color transfer. V2 computes soft shadows, reflections, GGX highlights and glass refraction. It uses the 32 largest emissive surfaces as approximate local lights and traces one reflection and up to eight transparent interfaces.

- `--daylight 0.72 -0.49 0.24` gives the default XYZ direction from the scene toward the light. Adjust it to suit the windows. The vector must be nonzero.
- `--samples 24` starts with 12 samples and refines edges and unevenly lit areas up to 24. Adaptive sampling starts at 8 samples. Use `--uniform` to spend the full budget on every diffuse surface.
- `--quality studio` uses the original studio lighting and ignores the daylight direction.

[Local Scout preview](../scout/README.md#local-v2-preview) keeps the scene in memory as you move the camera. To render saved shots, open the exact GLB in Scout Web and export its camera JSON.

```bash
python3 geometry/render_v2.py projects/room/r02/scene.glb --scout projects/room/Cameras.json --out projects/room/v2
```

The JSON replaces the embedded camera list. V2 checks the GLB ID and meter scale. If the GLB changes, export the cameras again. Hiding glass affects only the clay preview. Scout reads perspective lens shifts and near clipping within its control limits. For orthographic plans or camera roll, render the embedded GLB cameras directly.

### Finishes

Without `--materials`, V2 estimates finishes from Bob's color, metallic, roughness, emission and transmission values. It skips texture maps, script lights and the kitchen assembly animation. To override finishes, pass a project JSON file like this one.

```json
{
  "materials": {
    "oak": {"color": "#9d7050", "specular": 0.03, "finish": "wood"}
  },
  "parts": {"*_panel": "oak"}
}
```

Rules match GLB part names and accept `*` and `?` wildcards. The last matching rule wins. If a rule matches nothing, the render stops. Use `#RRGGBB` colors and a specular value from 0 to 1. Available finishes are `plain`, `wall`, `wood`, `wood_horizontal`, `stone`, `tile`, `reeded`, `glass`, `light`, `metal`, `sky` and `floor`. The [demo palette](demo/finishes.json) covers all 2,097 kitchen parts.

## Performance

The clay pass and V2 reuse compiled binaries. The cache holds binaries and their signatures under `$XDG_CACHE_HOME/clay-renderer` or `~/.cache/clay-renderer`. Models and images stay in the working directories. The cache entry expires when source files, build options or the tools used to compile them change. Keep g++ installed. Set `CLAY_CACHE_DIR` to an absolute private path or use `CLAY_NO_CACHE=1` to recompile.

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
