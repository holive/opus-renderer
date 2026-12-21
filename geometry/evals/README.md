# Test a change to room reconstruction

Run `python3 -m unittest discover -s geometry -v` at the repository root. Install the [review dependencies](../README.md) and SciPy. Set BOB to the tested executable. Set CLAY_PARITY=1 for the optional Blender and Scout checks. Check the skipped count before reporting coverage.

The local controls include a flat front and a recessed one with identical bounds, a missing front, a separate handle, a shifted part, a clipped point, decoration used as a proxy, a reused camera anchor, a changed input image and repeated decorative solids. A synthetic camera test predicts points excluded from fitting. These tests exercise the tools. To test how an agent interprets an image, run the following comparison.

## Whole-room trial

1. Choose a furnished room with several views. Reserve a distinct angle that reveals some of the same parts. Keep the references, outputs and scores private. Use separate working directories and give each modeler only the input views.
2. Have a separate reviewer list visible criteria from the images before seeing either submission. Record the list and its hash. Cover small joints, profiles, counts, proportions, depth and spatial relationships. Group the checks by piece. Do not award points for props or finishes. Note any ambiguity.
3. Give two fresh agents the same model settings, time budget, tools and input order, each with a different revision of the repository. Use the same request, such as “Reconstruct the entire room from the supplied images following AGENTS.md. Deliver the editable model, GLB and clay comparisons.” Keep the rubric and other outputs private.
4. Freeze the submissions. Record hashes. Render the reserved angle using the same camera placement rule for both rooms. Use fixed architectural landmarks for framing when available. Document any geometry used for placement. Never correct geometry using that angle. Show a second pass with just the glass hidden when interiors matter.
5. Randomize the labels. Give the reviewer only the original images, anonymized solids, views and editable geometry. Score each criterion 2 for confirmed, 1 for partial and 0 for missing or contradicted. Give a range for unverifiable items. Resolve any evidence disputes before revealing assignments.
6. Publish separate outcomes for the furniture groups, layout and held-out view. Report misses even when the total is high. Separately count time or solids spent on props, describing how parts were classified. These counts indicate allocation and cannot establish accuracy or speed. Check independent endpoints and sections on the actual GLB.
7. Repeat on different rooms and with assignments reversed. A single comparison can reveal failure modes. It cannot establish an average improvement or certify hidden geometry.

Keep guides, tools and automated controls versioned. If the trial motivates new rules, record which revision was actually tested and retest the new rules separately.

## Compare geometry solvers

Run this separately from unit tests. From the repository root with NumPy, SciPy and Pillow installed, use two fresh Python processes. Both arms use the same observations. The control calls the existing per-camera fit and ray intersection. The candidate uses joint calibration followed by robust measurement.

```bash
python3 geometry/evals/room_holdout.py geometry control --validation > /tmp/room-control.json
python3 geometry/evals/room_holdout.py geometry joint --validation > /tmp/room-joint.json
```

Use a different geometry directory for the control to compare a previous checkout. Omit `--validation` for the pilot seeds. Add `--raw` for individual trials. The validation seeds were reserved after refining the consensus threshold on the pilot.

Each set has 16 synthetic rooms, half with three views and half with eight. Each room contributes nine held-out furniture dimensions across six conditions. The camera fit sees the architectural anchors only. The conditions pair exact or displaced wall and ceiling positions with ordinary marking noise, one additional bad anchor or one additional bad furniture mark. The 864 results are repeated observations of 16 rooms.

Compare `results.overall.estimates` and each condition. For the 6 mm threshold, use `requested` as the denominator so failed solves count as misses. Raw error statistics include provisional coordinates for diagnosis, even when the measurement CLI withholds a distance. Check `unflagged` alongside its coverage. It excludes flagged furniture endpoints. Review room anchor warnings separately. Timings cover fitting and measurement only. This benchmark assumes known correspondences and does not test image interpretation, occlusion, mesh reconstruction or fabrication readiness.

### Validation snapshot

Compared with `460ca3b` using `--validation` and the same 2 px noise model. The pilot used different rooms. We increased the radial consensus threshold from three to four times the marking noise before this run. The independent per-axis check stayed at 6 px.

| Condition | Requested | Control within 6 mm | Joint + robust within 6 mm | Control median error | Joint + robust median error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact planes, ordinary noise | 144 | 97 | 96 | 4.10 mm | 4.13 mm |
| Displaced planes, ordinary noise | 144 | 84 | 96 | 5.06 mm | 4.08 mm |
| Bad architectural mark, both plane conditions | 288 | 176 | 189 | 4.45 mm | 4.11 mm |
| Bad furniture mark, both plane conditions | 288 | 155 | 187 | 5.36 mm | 4.25 mm |
| All conditions | 864 | 512 | 568 | 4.64 mm | 4.19 mm |

Both arms returned all estimates. Of those, 699 control and 790 joint estimates had no furniture endpoint warning. Of those unflagged estimates, 432 and 530 respectively were within 6 mm. Robust measurement rejected all 32 injected furniture mistakes and no other observations in this set. That result depends on the errors being large (28–65 px) and isolated. Verify every rejection.

Overall 90th-percentile error fell from 17.12 to 14.46 mm. On exact planes with ordinary noise it rose from 12.76 to 13.74 mm. Median solver time in this run rose from 113 to 268 ms. Prefer the existing path when anchors are reliable. Rerun on fresh cases before making either experimental option the default.
