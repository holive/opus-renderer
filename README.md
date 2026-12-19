# Reconstruct a room in 3D with ChatGPT

ChatGPT builds an editable 3D scene from your photos and matches a camera to each view. The review script checks that every solid is closed and has positive volume.

Fast *clay previews* show the room in a plain matte finish. A 50% overlay on the photo helps you spot misaligned edges before adjusting the model or camera.

## One kitchen, two views

ChatGPT reconstructed this kitchen from [one photo](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg). The second view shows the depth of the shelf beside the oven.

| Original camera angle | From the left |
| --- | --- |
| [![Clay view with the refrigerator partly out of frame](docs/clay-reference.png)](docs/clay-reference.png) | [![The same kitchen from the left, showing the full refrigerator and cabinet depth](docs/clay-left.png)](docs/clay-left.png) |

The refrigerator is partly out of frame, so its width is an estimate. Verify dimensions on site before construction.

## Try it with your photo

Give ChatGPT access to this repository and the [required tools](geometry/README.md#run-the-kitchen-demo). Attach a room photo.

> Read AGENTS.md and the modeling guide. Reconstruct this room as an editable 3D scene using Bob for geometry and Embree for clay views. Check the camera angle with a photo overlay. Flag estimated dimensions. Return the GLB, .pipe file, project.json, overlay comparison and four-view board.

## Generate a new image

Open the GLB in [Scout](scout/README.md#public-viewer) to explore the room in your browser. Save camera angles to reuse after edits. For portrait shots, select 9:16 before framing the shot. Save the clay render and send it to ChatGPT with the original photo.

> Make a realistic image of this kitchen. Match the clay render’s camera angle and layout. Use the photo for materials and lighting. Keep the appliances, open shelf, doors and drawers in place. Change only the upper cabinets to light oak.

Compare the result with the clay render. For exact geometry, [render the model directly in V2](geometry/README.md#render-with-v2).

[Technical guide](docs/guide.md) · [Check the reconstruction](docs/guide.md#check-the-reconstruction) · [Lighting and quality](geometry/README.md#lighting-and-quality)
