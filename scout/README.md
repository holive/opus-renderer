# Opus Scout

Choose camera angles in a lightweight browser copy of a Blender scene. The viewer runs offline with Three.js, WebGL 2 and a built-in gzip-compressed GLB. It uses the evaluated mesh at one frame. The kitchen demo opens with five views including the original Story framing.

![Kitchen in the offline viewer](preview.jpg)

## Public viewer

[Opus Scout Web](https://holive.github.io/opus-scout/) starts with a file picker. Share the viewer URL and deliver the GLB separately. The viewer handles one local static GLB at a time, without analytics, persistent storage or a server upload. Export the JSON before closing the tab. For an existing project, import its matching camera JSON after opening the GLB. The scene ID is derived from the exact GLB bytes. A standalone GLB has no Blender frame, so its camera file uses a null frame. Open the correct pose before importing. For the V2 kitchen select Blender frame 192. Re-export the shots if your old scene ID differs.

To build from the repository root, run `cd scout && npm ci && node web/pack.mjs`. Only `scout/dist/public/index.html` belongs on the public site. Never publish the parent dist directory, embedded viewer, GLB, source project, thumbnails or camera files. To exercise the loader and confirm the camera hash after a kitchen build, run `node web/test.mjs dist/scene.glb dist/scene.json` from scout/. Export in meters with +Y up and no mesh compression. Use a self-contained GLB 2.0 up to 100 MB. The public viewer strips material images and ignores animation.

## Local V2 preview

With a [Bob review](../geometry/README.md) on a Linux workstation, build Scout Web once and start a private preview session from the repository root.

```bash
(cd scout && npm ci && node web/pack.mjs)
python3 geometry/preview_v2.py projects/demo/bob/ambiente.glb --materials geometry/demo/finishes.json
```

Open the printed loopback URL on that computer. Keep the session URL private. The page opens the specified GLB automatically. During navigation you see clay. Once the camera settles, V2 sends a 440 px draft and then a 1280 px PNG. The button **V2** switches between clay and materials. The download button saves the refined image. Export the JSON for a higher resolution render. Glass visibility is editable in clay only.

The session keeps one Embree scene in memory. Press Ctrl+C to stop it. Restart after changing the GLB, palette or `--daylight X Y Z`. Omit the demo palette for other rooms. The public page keeps its offline policy and has no local V2 connection.

With Python Playwright and a Chromium executable, verify the controls, portrait output, public isolation and late responses using `CHROMIUM=/usr/bin/chromium python3 scout/test_preview.py projects/demo/bob/ambiente.glb`.

## Render Bob shots in V2

Open the exact `ambiente.glb` from the Bob review and export the camera JSON. The viewer source here reads Bob perspective shifts and near clipping. Use the embedded cameras directly in V2 for orthographic plans or camera roll.

```bash
python3 geometry/render_v2.py projects/sala/r02/ambiente.glb --scout projects/sala/Opus-Cameras.json --out projects/sala/v2
```

The renderer checks the GLB identity and expects a static Scout Web export in meters. Glass visibility in Scout affects only the preview. For Blender projects, follow the import instructions below.

## Build the kitchen

From the repository root, use Linux, Blender 4.3.2 and Node.js 22 or newer with npm. The first build downloads pinned JS dependencies. The standalone file needs no dependencies or server on the viewer's device. A current browser with WebGL 2 and DecompressionStream is required.

```bash
bash scout/build.sh --kitchen
```

Open `scout/dist/Opus-Scout.html` in a browser. Send just that HTML for review. It contains the actual geometry, so share it only with authorized recipients. The GLB and manifest stay under `scout/dist/`. The demo reads the root Opus-Kitchen.blend at frame 192, corresponding to film index 191. The command does not run the film pipeline.

## Build another environment

```bash
bash scout/build.sh projects/sala/ambiente.blend 'Sala' 1
```

Use the frame number from Blender, or omit it to use the saved frame. Keep each build and its manifest separately if several projects are in progress. The next build replaces the current viewer. The exporter uses the active view layer, evaluated meshes, curves, surfaces, text and metaballs. Check that the visible geometry represents the intended shot. Any hidden client details in exported geometry can be inspected.

The flattened GLB uses meters, Y up and a clay material. Glass panels with a single material named `Reeded glass` or `Vidro Scout` form a separate layer. The browser switch shows those panes as opaque clay for inspection. No PBR textures, lights, rig, edit history or animation are shipped. Browser navigation and saved shots use Blender Z up.

The default initial views come from perspective cameras in the scene. Use the geometry module's named cameras to supply the four board angles. The viewer uses level horizons, ignores camera roll, and skips vertical and orthographic cameras. It uses a provisional orbit point three meters ahead for imported views. A scene without cameras starts from a bounding-box overview.

## Use the viewer

- Drag to orbit, right-drag to pan, double-click to choose a pivot, scroll to move in or out. Pinch and use two fingers on touchscreens.
- Choose **Caminhar**, drag to look, use WASD or arrows to move and Q/E for height. Movement is free and can pass through walls. With level enabled, the vertical look gesture shifts the lens.
- G cycles through thirds and center guides. F expands the view. R returns to the initial shot. Ctrl/Cmd Z undoes a camera adjustment. The image button downloads a clean PNG at up to 1920 px on the long edge.
- **Salvar ângulo** adds a view. Use the three dots beside a shot to rename it, reorder it, replace its framing, delete it or download just that angle. **Prévia** interpolates between saved views. Different aspect ratios and glazing states switch at the next key. The preview is for planning and can pass through objects.
- **Exportar câmeras** includes all saved shots, including presets. Export a single shot through its menu if desired. **Importar** replaces the list after confirmation. Browser storage is best effort for local files. Keep the exported JSON for durable handoff.

## Bring shots into Blender

Use the original .blend for the exported project and a new destination. For the demo run

```bash
blender -b Opus-Kitchen.blend --python-exit-code 1 --python-expr 'import bpy; bpy.context.scene.frame_set(192)' \
  -P scout/import_shots.py -- Opus-Cameras.json scout/dist/selected.blend
```

The importer creates cameras in an Opus Scout collection and linked scenes named Scout 01, Scout 02, etc. Select a scene in Blender to switch both camera and output aspect. The base scene is retained. Browser glass visibility is a review aid and is stored as metadata. Blender uses the original materials. Match the source file yourself when importing in Blender. The script checks units but does not rebuild and hash the model.

Each JSON shot has position and target in meters, aspect as width divided by height, focal length in mm, shiftX and shift in fractions of the long edge and a near clip in meters. Coordinates use Blender right-handed Z up. The sensor is 36 mm AUTO, far clip 500 m, with no roll. Scene IDs identify the exported GLB. The JSON contains individual shots and the suggested interval, without baked animation keys.

## Verify

```bash
node scout/check_pose.mjs Opus-Cameras.json scout/dist/points.json
blender -b scout/dist/selected.blend --python-exit-code 1 \
  -P scout/check_pose.py -- scout/dist/points.json
```

This tests 16 points per shot using the actual viewer projection and Blender's world_to_camera_view after reopening the file. Run against a fresh import. For optional browser checks use Python Playwright with Chromium installed and run `python3 scout/test_browser.py`. Set CHROMIUM to a specific executable if needed.

Three.js, Lucide and Manrope font license notices are embedded in the HTML.
