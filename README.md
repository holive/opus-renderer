# Reconstruct a room in 3D with ChatGPT

Use the same workflow for each room. ChatGPT builds an editable 3D scene from your photos and matches a camera to each view. The review script checks that each solid is closed and has positive volume.

You get fast *clay previews* with a plain matte finish. Each comparison shows the original photo, the preview and a 50% overlay. If the edge of a counter or a window frame doesn't line up, you can see where to adjust the model or camera.

Open the scene in [Scout](scout/README.md#public-viewer) to inspect it from any angle in your browser. Save the views and render them again after each edit.

## One kitchen, two views

ChatGPT reconstructed this kitchen from [one photo](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg). The second view shows the depth of the shelf beside the oven. The drawers still line up.

| Original camera angle | From the left |
| --- | --- |
| [![Clay view with the refrigerator partly out of frame](docs/clay-reference.png)](docs/clay-reference.png) | [![The same kitchen from the left, showing the full refrigerator and cabinet depth](docs/clay-left.png)](docs/clay-left.png) |

The photo shows only part of the refrigerator, so ChatGPT estimated its width. Verify dimensions on site before construction.

## Try it with your photo

Give ChatGPT access to this repository and the [required tools](geometry/README.md#run-the-kitchen-demo). Attach a room photo and send this prompt.

> Read AGENTS.md and the modeling guide. Reconstruct the room in this photo as an editable 3D scene. Use Bob for geometry and Embree for clay views. Overlay the render on the photo to check the camera angle. Tell me which dimensions you estimated. Return the GLB, the .pipe file, project.json, the overlay comparison and a board with four views.

## Generate a new image

Open the GLB in [Scout](scout/README.md#public-viewer). Choose an angle and save a clay render. For a portrait image, set the aspect ratio to 9:16 before framing the shot.

Send ChatGPT the clay render and the original photo together.

> Make a realistic image of this kitchen. Use the clay view for the camera angle and layout. Use the original photo for materials and lighting. Keep the appliances, open shelf, doors and drawers in place. Change only the upper cabinets to light oak.

Check the generated image against the clay render. ChatGPT can still change details. If you need the exact geometry, [render the model directly in V2](geometry/README.md#render-with-v2).

[Technical guide](docs/guide.md) · [Check the reconstruction](docs/guide.md#check-the-reconstruction) · [Lighting and quality](geometry/README.md#lighting-and-quality)
