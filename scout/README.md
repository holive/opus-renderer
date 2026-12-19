# Scout

Open a GLB in Scout Web to choose camera angles and save them for V2 or Blender. For offline reviews, you can also build a single HTML file with a Blender scene embedded. The kitchen example opens with five shots, including the original portrait view.

![Kitchen in the offline viewer](preview.jpg)

## Public viewer

Build Scout Web from the repository root with Node.js 22 or later.

```bash
(cd scout && npm ci && node web/pack.mjs)
```

Open `scout/dist/public/index.html` locally or serve it over HTTPS. Choose a self-contained GLB 2.0 file up to 100 MB. Export in meters with +Y up and mesh compression off. Scout loads one static model at a time and skips material images and animation. Your model stays in the browser. The public viewer has no analytics or persistent storage.

**Export your cameras before closing the tab.** To resume, open the same GLB and import the matching JSON. The scene ID comes from the exact GLB bytes. If the ID changes, export new shots. A standalone GLB has no Blender frame, so the camera file uses a null frame. Select the matching pose before importing into Blender. For the V2 kitchen, use frame 192.

If you host the viewer, publish only `scout/dist/public/index.html`. Share the model separately. Keep the parent directory, embedded viewer, GLB, source files, thumbnails and camera exports private.

After building the kitchen, run `node scout/web/test.mjs scout/dist/scene.glb scout/dist/scene.json` from the repository root to check the loader and camera hash.

## Local V2 preview

With a [Bob review](../geometry/README.md) on a Linux workstation, build Scout Web once and start a private preview session from the repository root.

```bash
(cd scout && npm ci && node web/pack.mjs)
python3 geometry/preview_v2.py projects/demo/bob/scene.glb --materials geometry/demo/finishes.json
```

Open the URL printed in the terminal on the same computer and keep it private. Scout loads the GLB automatically. You see clay while you move the camera. When you stop, V2 sends a 440 px draft followed by a 1280 px PNG. Click **V2** to switch between clay and materials. The download button saves the refined image. Export the JSON for a higher resolution render. Glass visibility is editable in clay only.

The session keeps one Embree scene in memory. Press Ctrl+C to stop it. Restart after changing the GLB, palette or `--daylight X Y Z`. Omit the demo palette for other rooms. The public page keeps its offline policy and has no local V2 connection.

With Python Playwright and a Chromium executable, verify the controls, portrait output, public isolation and late responses using `CHROMIUM=/usr/bin/chromium python3 scout/test_preview.py projects/demo/bob/scene.glb`.

## Render Bob shots in V2

Open the exact `scene.glb` from the Bob review and export the camera JSON. Scout reads lens shifts and near clipping from Bob perspective cameras. Use the embedded cameras directly in V2 for orthographic plans or camera roll.

```bash
python3 geometry/render_v2.py projects/room/r02/scene.glb --scout projects/room/Cameras.json --out projects/room/v2
```

The renderer checks the GLB identity and expects a static Scout Web export in meters. Glass visibility in Scout affects only the preview. For Blender projects, follow the import instructions below.

## Build the kitchen

From the repository root, use Linux, Blender 4.3.2 and Node.js 22 or newer with npm. The first build downloads pinned JS dependencies. To open the standalone file, use a current browser with WebGL 2 and DecompressionStream. It runs offline using Three.js and an embedded, gzip-compressed GLB.

```bash
bash scout/build.sh --kitchen
```

Open `scout/dist/Scout.html` in a browser. Send just that HTML for review. It contains the actual geometry, so share it only with authorized recipients. The GLB and manifest stay under `scout/dist/`. The demo reads `Kitchen.blend` at frame 192, corresponding to film index 191. The command does not run the film pipeline.

## Build another environment

```bash
bash scout/build.sh projects/room/scene.blend 'Room' 1
```

Use the frame number from Blender, or omit it to use the saved frame. Keep each build and its manifest separately if several projects are in progress. The next build replaces the current viewer. The exporter uses the active view layer, evaluated meshes, curves, surfaces, text and metaballs. Check that the visible geometry represents the intended shot. Any hidden client details in exported geometry can be inspected.

The flattened GLB uses meters, Y up and a clay material. Glass panels with a single material named `Reeded glass` or `Scout glass` form a separate layer. The browser switch shows those panes as opaque clay for inspection. No PBR textures, lights, rig, edit history or animation are shipped. Browser navigation and saved shots use Blender Z up.

Scout starts with the scene's perspective cameras. Use the geometry module's named cameras to supply the four board angles. The viewer uses level horizons, ignores camera roll, and skips vertical and orthographic cameras. It uses a provisional orbit point three meters ahead for imported views. A scene without cameras starts from a bounding-box overview.

## Use the viewer

- Drag to orbit, right-drag to pan, double-click to choose a pivot, scroll to move in or out. Pinch and use two fingers on touchscreens.
- Choose **Walk**, drag to look, use WASD or arrows to move and Q/E for height. Movement is free and can pass through walls. With level enabled, the vertical look gesture shifts the lens.
- G cycles through thirds and center guides. F expands the view. R returns to the initial shot. Ctrl/Cmd Z undoes a camera adjustment. The image button downloads a clean PNG at up to 1920 px on the long edge.
- **Save shot** adds a view. Use the three dots beside a shot to rename it, reorder it, replace its framing, delete it or download just that angle. **Preview** interpolates between saved views. Different aspect ratios and glazing states switch at the next key. The camera can pass through objects during playback.
- **Export cameras** saves all shots and presets to one JSON file. **Import** replaces the list after confirmation. Browsers can clear local storage. Keep the exported JSON as a backup.

## Bring shots into Blender

Open the original `.blend` and choose a new output path. This example imports the five kitchen shots.

```bash
blender -b Kitchen.blend --python-exit-code 1 --python-expr 'import bpy; bpy.context.scene.frame_set(192)' \
  -P scout/import_shots.py -- Cameras.json scout/dist/selected.blend
```

The importer creates cameras in a Scout collection and linked scenes named Scout 01, Scout 02, etc. Select a scene in Blender to switch both camera and output aspect. The importer keeps the base scene and records glass visibility as metadata. Blender uses the original materials. Check that you opened the matching source file. The importer verifies units but doesn't rebuild the model to check its hash.

Each JSON shot has position and target in meters, aspect as width divided by height, focal length in mm, shiftX and shift in fractions of the long edge and a near clip in meters. Coordinates use Blender right-handed Z up. The sensor is 36 mm AUTO, far clip 500 m, with no roll. Scene IDs identify the exported GLB. The JSON contains individual shots and the suggested interval, without baked animation keys.

## Verify

```bash
node scout/check_pose.mjs Cameras.json scout/dist/points.json
blender -b scout/dist/selected.blend --python-exit-code 1 \
  -P scout/check_pose.py -- scout/dist/points.json
```

This tests 16 points per shot using the actual viewer projection and Blender's world_to_camera_view after reopening the file. Run against a fresh import. For optional browser checks use Python Playwright with Chromium installed and run `python3 scout/test_browser.py`. Set CHROMIUM to a specific executable if needed.

Three.js, Lucide and Manrope font license notices are embedded in the HTML.
