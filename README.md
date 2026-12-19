# From a photo to an editable 3D scene with ChatGPT

When you ask ChatGPT to show the same kitchen from another angle, the counter can get wider or a drawer can disappear.

Here, ChatGPT builds an editable 3D model from your photo. You move the camera in that model, so the cabinets stay where you put them. Each angle gives you a new reference image in *clay*, a plain matte finish that makes shapes and proportions easy to see.

## One kitchen, two views

ChatGPT reconstructed this kitchen from [one photo](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg). In the second image, you can see how far the shelf beside the oven extends behind the basket. The drawers still line up.

| Original camera angle | From the left |
| --- | --- |
| [![Clay view with the refrigerator partly out of frame](docs/clay-reference.png)](docs/clay-reference.png) | [![The same kitchen from the left, showing the full refrigerator and cabinet depth](docs/clay-left.png)](docs/clay-left.png) |

The photo cuts off part of the refrigerator, so its width is an estimate. Check dimensions on site before building anything.

## Try it with your photo

In a ChatGPT session with access to this repository and the [required tools](geometry/README.md#run-the-kitchen-demo), attach a photo and ask for a reconstruction.

> Read AGENTS.md and the modeling guide. Reconstruct the room in this photo as an editable 3D scene. Use Bob for geometry and Embree for clay views. Overlay the render on the photo to check the camera angle. Tell me which dimensions you estimated. Return the GLB, the .pipe file, project.json, the overlay comparison and a board with four views.

## Use the model to guide a new image

Open the GLB in [Scout](scout/README.md#public-viewer), pick a camera angle and save a clay image. For a portrait shot, set the aspect ratio to 9:16 before you frame it. Attach the clay view and the original photo to the same message.

> Make a realistic image of this kitchen. Use the clay view for the camera angle and layout. Use the original photo for materials and lighting. Keep the appliances, open shelf, doors and drawers in place. Change only the upper cabinets to light oak.

If you decide to widen the shelf, edit it once in the model and render the saved angles again. The new width carries through to every view.

ChatGPT can still change details, so compare the generated image with the clay view. For an image that follows the geometry directly, [render the scene in V2](geometry/README.md#render-with-v2).

[Technical guide](docs/guide.md) · [Check the reconstruction](docs/guide.md#check-the-reconstruction) · [Lighting and quality](geometry/README.md#lighting-and-quality)
