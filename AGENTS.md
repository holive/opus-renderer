# Reconstructing rooms from images

For photos, renders, screenshots or floor plans, read the [modeling guide](geometry/modeling.txt) and [geometry instructions](geometry/README.md). Inventory the attachments, write one Bob `.pipe` model and define the cameras in `project.json`. If the user supplies a single image, proceed and identify what you had to estimate. Keep existing Blender projects in their original format.

For new Bob rooms, follow the [furniture review](geometry/furniture.md). Inventory every furniture assembly before writing geometry. Spend the detail budget on its visible construction. Check each assembly against its own reference crops with fixed cameras. Deliver the inventory, measurements and unresolved items with the model. Existing Blender projects and the kitchen regression demo keep their own workflows.

Keep client references and outputs under `projects/`. Deliver the editable source, GLB, clay board and reference comparisons. Use the kitchen in `geometry/fixtures/` for regression tests or when the user specifically asks for that kitchen.

To render materials, run `geometry/render_v2.py` on the approved `scene.glb` with the project's palette. Pass the matching Scout camera JSON with `--scout` when available.

Render the kitchen film with V2 and the root `k.bin` cache. Keep the kitchen generator separate from new reconstructions.

To choose camera angles, follow the [Scout guide](scout/README.md). Open a Bob GLB in Scout Web or build a standalone viewer from the correct Blender file. Import camera JSON into a new copy of the matching Blender scene.
