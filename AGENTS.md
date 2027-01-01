# Reconstructing rooms from images

For new Bob rooms, read the [modeling guide](geometry/modeling.txt) and [geometry instructions](geometry/README.md). Inventory the attachments and match the geometry and cameras to the references. With one photo, proceed and note estimates. Keep the originals, editable `.pipe`, `project.json` and other modeling inputs local under `projects/`.

Use the [furniture guide](geometry/furniture.md) to inventory every assembly internally before modeling. Read the original images closely and model the visible construction of each piece. Reserve batch crops, fidelity checks and reports for an explicit review or evaluation request.

**Return only `scene.glb` by default.** Keep the reference and plan cameras. Skip the four board cameras.

```bash
python3 geometry/export_glb.py projects/room/project.json --out projects/room/scene.glb
```

Stop after export. Only run `review.py`, renderers or evaluation tools when requested. Generate boards, images, overlays, reports, PDFs, HTML viewers, ZIPs or other deliverables only on request.

Keep existing Blender projects in their original format. Use the kitchen in `geometry/fixtures/` for regression tests or when the user specifically asks for that kitchen.

To render materials, run `geometry/render_v2.py` on the approved `scene.glb` with the project's palette. Pass the matching Scout camera JSON with `--scout` when available.

Render the kitchen film with V2 and the root `k.bin` cache. Keep the kitchen generator separate from new reconstructions.

To choose camera angles, follow the [Scout guide](scout/README.md). Open a Bob GLB in Scout Web or build a standalone viewer from the correct Blender file. Import camera JSON into a new copy of the matching Blender scene.

## Promob visual fallback

When estimating cameras or matching surfaces from Promob inputs, run the [Promob importer](geometry/promob.md) first. If it writes `agent_request.json` and the report says `pending`, perform one visual review yourself using the original images. Follow the [visual review protocol](geometry/promob.md#visual-review) and save the observations under the local project. Rerun with the same ordered inputs and options, adding `--marks` and a new output directory. Do not ask the user to click points. Skip this pass if a configured agent already processed the request.

Keep accepted cameras intact. Never invent hidden corners, physical sizes or correspondence checks. A surface match only covers its marked plane. When validation still fails, retain the review status and continue with the existing modeling workflow. Ask for another angle only if a missing observation blocks the requested result.
