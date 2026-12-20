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
