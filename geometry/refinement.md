# Fit cameras and shared dimensions

Use these tools during modeling when several views overlap. A single photo, a trusted fixed camera rig or a routine GLB export needs no new step. Keep the original project and compare independent measurements before adopting a fit. All files below stay in the project directory.

## Joint calibration

Use the [standard fit](furniture.md#calibrate-the-camera) for known anchors. Choose `--joint` if the same uncertain coordinate appears in multiple landmarks. The solver adjusts the camera poses, focal lengths and selected coordinates together. It needs SciPy and reasonable starting cameras. It does not detect correspondences, model lens distortion or infer a metric scale from images alone.

Start with measured reference points spread across the room, including different depths. Use at least four distinct non-collinear marks per adjustable camera, preferably eight or more. Keep enough hard constraints to establish scale, orientation and origin. The solver rejects rank-deficient image geometry even when prior estimates would yield a numerical answer. Keep some landmarks out of the fit for validation.

In `landmarks.json` key each landmark by name. This fragment illustrates two ceiling marks within a larger set.

```json
{
  "left": {
    "xyz": [0, 3.1, 2.7], "sigma": [0, 0.08, 0.05],
    "groups": [null, "back", "ceiling"],
    "pixels": {"CAM_REF_01": [230, 110], "CAM_REF_02": [310, 140]}
  },
  "right": {
    "xyz": [3.6, 3.1, 2.7], "sigma": [0, 0.08, 0.05],
    "groups": [null, "back", "ceiling"],
    "pixels": {"CAM_REF_01": [1040, 115], "CAM_REF_02": [932, 94]}
  }
}
```

- `xyz` and `sigma` are in metres. A missing sigma vector or a zero component locks the corresponding coordinates. Positive values are starting uncertainties (one standard deviation). Here the X coordinates are surveyed.
- Matching labels on the same axis tie coordinates into one parameter with one prior. Use the same initial coordinate and sigma for every member. A null label or omitted group list leaves an axis independent.
- Use upright native image pixels. Marking noise defaults to 2 px per axis. Keep orthographic and plan cameras fixed. Repeat `--fixed CAMERA` for known perspective poses. Use `--lock-lens` to hold focal lengths. Shifts and unused cameras stay unchanged.

```bash
R=projects/room
python3 geometry/calibrate.py "$R/project.json" "$R/landmarks.json" \
  --joint --pixel-sigma 2 --max-px 6 --out "$R/fitted.json"
```

The optional `--max-px` rejects the entire fit if any observed axis exceeds the limit. A rejected fit writes no file. Choose tolerances before seeing the result. Review the worst marks on the originals. If the camera model or reference geometry is wrong, a different pixel tolerance cannot fix it.

The new project records fitted cameras, the cumulative `calibration_pixels` map and a `joint_fit` summary with solved `points`, `point_std_m`, view residuals and the ten worst marks. Zero uncertainty on a locked parameter reflects the input constraint. Apply the solved dimensions to the editable Bob script yourself. Calibration never rewrites it.

## Measure furniture after fitting

Use a separate [points file](furniture.md) and calibrated cameras. With at least three views, `--robust` compares candidate intersections and refits consistent marks in pixel space. A mark votes for a candidate within four times the assumed pixel noise in radial distance. A unique majority is required to reject an observation. The separate `--px` limit still applies per axis to every original mark. For distance estimates, put pairs such as `{"width":["left_edge","right_edge"]}` in `pairs.json`.

```bash
python3 geometry/measure.py "$R/fitted.json" "$R/points.json" \
  --robust --pixel-sigma 2 --px 6 --distances "$R/pairs.json"
```

Check **all** views. A rejected observation is a request to recheck the mark, camera or object. An ambiguous vote cannot identify the wrong mark and returns null distances. Two rays or one known plane can yield a position without providing enough evidence to isolate a mistake. Exit 1 retains diagnostics for rejected, ambiguous or out-of-tolerance measurements. Exit 2 signals invalid input or an unsolvable case.

The point and distance uncertainties are local linearized estimates in millimetres. They assume fixed calibrated cameras and planes, independent landmark errors and correct inlier selection. They exclude calibration uncertainty, scale bias and hidden construction. Do not use them as fabrication tolerances.

Use the chosen project for the [GLB export](README.md#export-the-glb). Keep every pixel that influenced the model separate from [independent part checks](furniture.md#check-individual-parts).
