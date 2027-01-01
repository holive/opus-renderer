# Promob input analysis

This optional step runs locally before V2. It does not change the renderer,
the original screenshots, or the input GLB. It needs Python, NumPy, SciPy
and Pillow. Install the Tesseract executable with English language data for
automatic number reading. Confirmed dimensions supplied with `--mm` bypass OCR.

## Screenshots

Use a full Promob desktop screenshot with the tool panel on the right.
Select one rectangular module in perspective, with the four front corners
and the two upper rear corners visible. The prototype expects a level
camera roll, square pixels, straight edges and visible depth. It works best
when the module fills much of the viewport. Use the same physical module
and front face in all images in one batch.

```bash
python3 geometry/promob_import.py angle1.jpg angle2.jpg --out check
python3 geometry/promob_import.py angle1.jpg --mm 900 740 420 --out confirmed
```

Use a new output directory. Check `report.json` and the extracted
`CAM_REF_*.png` views. A successful command may still report `review`.
A failed detection does not create a substitute camera. If a module is
clipped, use a wider view. If the numbers are uncertain, confirm width,
height and depth in millimetres. The panel reader assumes the standard
resize form or compact properties grid. Custom layouts, rotations, dark
themes and unreadable digits can defeat the heuristics. The status bar can
show nominal catalog dimensions. A footer alone cannot authorize export.
If two different readings fit, the scale needs confirmation. Even an
accepted camera cannot establish absolute scale from ratios alone.

`viewport` is [left, top, right, bottom] in the upright full screenshot,
with right and bottom exclusive. Six detected screen coordinates are ordered
front top, front bottom, rear top, each pair left to right. The fit uses the
viewport centre as the principal point. `validation.both_px` tests both rear
corners held out of a four-corner fit. `single_px` tests each separately
after adding the opposite corner. The final six-point fit is reported
separately. These are internal consistency checks on detected points,
not errors against an independently measured physical camera.

## Use a camera in V2

Only pass `--scene` for a static Bob GLB already registered to the anchor
module. Its front centre must be the origin in metres, with X right, Y
into the cabinet and Z up. The tool cannot infer this transform from an
arbitrary room. With accepted inputs and matching dimensions the tool
writes `scout.json` for the cropped images. It requires the exact same
GLB for rendering. Confirm that every view used the same anchor before
rendering a batch.

```bash
python3 geometry/promob_import.py angle1.png --scene aligned.glb --out imported
python3 geometry/render_v2.py aligned.glb --scout imported/scout.json --out preview
```

The Python function `promob_camera.calibrate(size, viewport, corners, dimensions)`
also accepts externally detected or confirmed points. It returns full-frame
and cropped V2 specs. Only consume them when `accepted` is true. The detector
supports screenshots up to 2560 pixels on the longer edge, with at least
128 pixels on the shorter edge. Batches support 1–12 images.

## Real renders and overlap

```bash
python3 geometry/promob_import.py day.jpg night.jpg side.jpg --renders --out overlap
```

Clean renders skip the desktop frame and OCR. For multiple views the tool
compares upright local gradients at three scales and tests mutual matches
against a dominant plane. `overlap_candidate` is a hint for selecting
image pairs. `median_px` measures only the inlier matches in the resized
views (long edge at most 1024 pixels). It can be small on a wall while
objects in front of that wall have large errors. Never use it as a depth
test, to transfer light strips, or to approve a pose. Clean renders
produce no Scout export. `shared_pose_verified` remains false until a
separate registration step can verify a common 3D frame.

Run the focused tests with `python3 -m unittest discover -s geometry -p 'test_promob*.py'`.
