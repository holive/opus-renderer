# Model furniture in a whole room

Aim to match **every visible furniture feature**. A single missing drawer fails that piece. Keep the rest of the scene useful for framing and scale. Keep the inventory and measurements local. By default, [export only the GLB](README.md#export-the-glb). Generate batch crops, comparisons and reports only for a requested review or evaluation.

## Decide what to model before writing Bob code

1. Give every built-in and freestanding piece an ID. Group by construction, splitting an assembly if a small feature would disappear in a wide view. Include the bed frame, table or chair even if partly covered. Reconcile the same piece across views, mirrors and different poses.
2. List the visible parts and their order, widths, joint positions, profiles, returns, depth cues and supporting image regions. Zoom in on the original images at full resolution. Count repeated parts from the clearest view. Flag contradictions, shadows and unobserved edges. Never count a reflection as another assembly.
3. Record the room shell, openings and fixed services for camera calibration and clearance. Keep appliance envelopes, controls and cutouts that affect fit. Use simple shapes for bedding, plants, clothing and props. Preserve their occlusion and scale. Represent a plant with its pot and a few masses. Use one envelope for a throw. Skip individual leaves, fringe strands and fabric stitches unless the user asks for them. When furniture checks still fail, spend the next pass on the failed features.
4. For a requested evaluation, choose tolerances in original pixels before seeing the result. Ground them in edge blur or annotation uncertainty. Reserve visible joints and endpoints outside the camera fit. Where possible set aside an entire angle until the model is frozen. Record which references informed corrections. After using a check for tuning, label it as fitted and find a fresh check.

## Inspect how each part is built

| Evidence in the crop | What to build and check |
| --- | --- |
| Inset grip or groove | Remove material with a cutter or extrude the actual profile. Trace its start, stop, slope and handedness. Inspect the opposite edge and the side view. |
| Attached handle | Model its projection and attachment. Check its shadow and gap. |
| Repeated fronts or battens | Separate solids with gaps, reveal widths, alignment and end margins. Keep the same count across views. |
| Open niche | Model the back plane, exposed edges, lining, open side and setback. Include light channels where visible. |
| Wardrobe or display | Separate frames, glazing and tracks. Inspect the interior with only glass hidden. |
| Counter, plinth or end panel | Keep thickness, overhang, seams and recesses distinct from the cabinet body. |

In Bob a cutter can be an extruded 2D profile. The example below opens the top edge of a drawer front. The face points toward negative Y. Adapt the section to the source.

```text
_blank = box(.48,.021,.22,at=(.24,.0105,.11))
_tool = extrude2d([(-.01,.197),(.34,.197),(.36,.225),(-.01,.225)],-.012,.005) | rot(90,0,0)
unit_drawer_1 = _blank | cut(_tool)
```

### Check the assembly in section

Even perfectly aligned fronts can hide an incorrect grip profile or cabinet joint. For each supplied section or detail, verify its scale against a labeled dimension and locate the cutting plane and viewing direction. Reconstruct which panels run through and where the top, back and dividers meet or stop. Trace the grip's slope, depth and endpoints. Compare a matching section of the model and check visible edges in another reference view when available.

Distinguish measured profiles from assumptions. Leave unsupported details unknown. Without sections, continue modeling and list the cuts that would resolve the most uncertainty, such as a cross section through the grip or a vertical section through the top and back. In a requested review, separate visual scores from physical errors such as gaps or overlapping panels.

## Measure a Bob project

Write `furniture.json` in the project folder. Record the IDs, features, unknowns, part counts and source regions before modeling. The example includes additional fields for an optional evaluation. Here is one piece. Add the others, using stable IDs and distinct part names. All pixel coordinates use the upright original image with origin at top left. Boxes are [left, top, right, bottom] with exclusive right and bottom. Points use fractions of a named solid's world-axis bounding box in XYZ. For example [0,0,1] is its top corner at minimum X and Y. Choose real, visible corners or edge centers. Inspect curved, beveled and cut edges separately.

```json
{
  "context": ["window opening, wall corner"],
  "simplified": ["books, vase"],
  "separations": [{"parts": ["unit_drawer_1", "unit_drawer_2"], "min_mm": 1}],
  "prop_limits": {"plant_*": 4, "throw_fringe_*": 0},
  "items": [
    {
      "id": "unit",
      "features": ["three equal fronts", "top recess ending diagonally"],
      "unknown": ["internal slides"],
      "counts": {"unit_drawer_*": 3},
      "primary": ["unit_drawer_*"],
      "crops": {"CAM_REF_01": [200, 120, 550, 650]},
      "sections": [
        {"part": "unit_drawer_1", "face": "y-", "sample": [0.3,0.95], "mm": [1,20]},
        {"part": "unit_drawer_1", "face": "y-", "sample": [0.9,0.95], "mm": [0,0.5]}
      ],
      "checks": [
        {"camera": "CAM_REF_01", "part": "unit_drawer_1", "at": [0,0,1], "uv": [241,312], "px": 3}
      ]
    }
  ]
}
```

### Prepare checks for a requested evaluation

Declare `separations` for pairs whose world-axis bounding boxes must be apart. Check each passage or door against the solid wall segments around its opening. A closed door can look correct even when embedded in an uncut wall. The check compares the largest signed gap across X, Y and Z to the specified minimum, allowing 0.001 mm of rounding. A negative value means overlapping envelopes. For rotated, hollow or interlocking parts inspect actual sections instead. This check does not simulate hinge motion.

Give each repeated decoration a stable prefix. Set `prop_limits` before modeling to track the maximum solids you intend to spend on each such group. These optional warnings are separate from the furniture result and exit code. A count alone cannot determine visual quality or modeling time. Review the silhouettes and any obstruction of furniture.

Declare the main structural part groups in `primary`. Each entry must be a positive pattern from `counts` and have at least one independent projected point on a matching part. A picture frame above a headboard cannot validate the headboard. Check the TV panel separately from the screen. A missing primary list or a group without independent measurements leaves the item unverified. The reviewer must still check that the chosen patterns cover the actual furniture.

Use one or more exact counts per item. Patterns use shell wildcards and match mesh names in the exported GLB. Avoid broad patterns that also match handles or drawer boxes. Use an empty checks list and explain why in unknown if nothing is measurable. The tool flags this as unverified. Count and point checks cannot certify the type of a pull or find an object omitted from the inventory. Inspect the cuts and compare the inventory to all images independently.

Use optional `sections` for cuts where a bounding box alone would miss a modeling error. The tool traces into the named mesh from its minimum (-) or maximum (+) bounding face. Sample coordinates are fractions along the two remaining axes in XYZ order. Above, the first ray must find a recess near the top left. The second must find the uncut face beyond the stop. A missing intersection fails. Pick the millimeter interval to test the modeled construction. Only claim a measured depth when the source establishes it.

### Check individual parts

For an individual evaluation, add `--per-part` to the final `fidelity.py` command below. The default checks one or more independent landmarks per primary group. Individual mode requires a reserved point on **each** matched primary mesh. In the example above, drawers 2 and 3 remain `unverified` until each has its own point. Counts, section rays, declared dimensions and calibration pixels cannot establish position. Record all pixels used to fit the camera or model in the active project's `calibration_pixels` before rendering the review.

The report lists `parts` by name, `unmeasured_parts` without independent landmarks and `missing_count` per pattern. A missing part or failed check gives `failed`. A wildcard alone cannot identify which name is missing. A `measured` result covers only the listed checks. One projected point can leave depth, orientation and most of the shape unconstrained. Check additional extremes and views where possible.

Optionally add `provenance` to an item to record the source and uncertainty of a dimension along a world axis. Use exact part names and include only documented axes. Choose `measured`, `estimated` or `guessed`, explain the basis and give a nonnegative uncertainty in millimeters. Individual mode reports these declarations separately. It never infers them from a passing check.

```json
{"provenance":{"unit_drawer_1":{"x":{"source":"estimated","basis":"Scaled from adjacent 600 mm opening","uncertainty_mm":8}}}}
```

### Fit and measure during modeling

Run these commands from the repository root as needed. Skip measurement if no intersections can be located.

```bash
R=projects/room
P="$R/project.json"
# Only if the cameras need fitting and have sufficient anchors
# python3 geometry/calibrate.py "$P" "$R/anchors.json" --out "$R/fitted.json"
# P="$R/fitted.json"
# With fixed cameras, measure before building the detailed model
python3 geometry/measure.py "$P" "$R/points.json" --px 3
```

If you fitted cameras, use `"$P"` in place of `projects/room/project.json` in the [GLB export](README.md#export-the-glb) to keep the fitted poses.

See [optional multi-view refinement](refinement.md) for uncertain dimensions, inconsistent observations or distance uncertainty.

### Calibrate the camera

Use SciPy and at least six well-spread 3D anchors per fitted perspective camera. Prefer several depths. Start from a reasonable pose. In anchors.json map camera names to [X,Y,Z,u,v] rows. Example for a box photographed from negative Y:

```json
{"CAM_REF_01":[[0,0,0,100,500],[1,0,0,500,500],[0,0,1,100,100],[1,0,1,500,100],[0,1,1,150,150],[1,1,1,450,150]]}
```

The solver varies eye, yaw, pitch and focal length, keeping shift, up and clipping fixed. Pass `--level` to keep the horizon level. It writes a new project next to the original and leaves unspecified cameras alone. It records the fitted pixels in `calibration_pixels`. A check within half a pixel per axis in the same view is flagged as a calibration anchor. Mark manually fitted landmarks the same way. Check for reused physical features independently, since two annotations can differ by more than half a pixel. With sparse or ambiguous evidence, document manual calibration and keep using project.json. Never claim real dimensions based only on a successful projection.

### Measure before detailing

With known cameras, leave both fitting lines commented and keep `P="$R/project.json"`. Trace long edges first. Mark where fronts, returns, rails and panel ends meet. In `points.json`, pair the same physical intersection across well-separated views of the same pose. For a point on an independently established plane, use one pixel and plane coefficients [a,b,c,d] for aX+bY+cZ=d. Here the foot lies on Z=0.

```json
{
  "top_joint": {"pixels": {"CAM_REF_01": [420,230], "CAM_REF_02": [317,245]}},
  "foot": {"pixels": {"CAM_REF_01": [420,560]}, "plane": [0,0,1,0]}
}
```

The tool uses original upright pixels and accepts perspective and orthographic references, including plans. It reports XYZ in meters and the largest reprojection error per axis for each view. Choose `--px` from annotation uncertainty. Exit 1 flags excessive error. Exit 2 means invalid input or unusable geometry. Recheck correspondences and weak viewing angles. A single ray cannot confirm its assumed plane. Skip measurement where depth is unconstrained.

Derive spans from the recovered endpoints. Use one named parameter for each shared joint, level or setback so adjacent parts meet. Resolve placement and clearances first, then divisions and profiles, then props. Keep input pixels out of `furniture.json` checks. Reprojection here measures fit only. Test the exported parts against reserved landmarks in other views.

## Review furniture only on request

Add the [board cameras and caption](README.md#full-clay-review) to the active project. From the repository root, set `R=projects/room` and `P="$R/project.json"` or use the fitted file. Run the first command to extract source crops and the last two after modeling.

```bash
python3 geometry/fidelity.py "$P" --crops "$R/inputs"
python3 geometry/review.py "$P" --out "$R/r02"
python3 geometry/fidelity.py "$P" "$R/r02"
```

Run a fresh review with the current tool. It saves evidence.json to detect changes to images, camera assignments, calibration pixels, comparisons, glass selection or GLB. Only group mode accepts older reviews that lack a calibration record. The last command writes local triptychs and report.json under r02/fidelity. Exit 0 means the listed checks passed. Exit 1 indicates discrepancies or insufficient landmark coverage. Exit 2 indicates invalid input or stale evidence. Keep all failures in the delivery. Do not drop an item or widen a tolerance to turn a failure into a pass.

### Review corrections

Keep cameras fixed, inspect each triptych and correct only the suspect geometry. For each revision retain the render, its inputs and the full report. State what changed when the old geometry was rendered from the new camera. Separate measured errors from unresolved depth, hidden hardware and conflicting views.
