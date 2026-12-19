# Change the camera angle without changing the room

A client asks to see the kitchen from the doorway. Ask ChatGPT for a new image and a drawer might disappear or the sink might move.

With this workflow, ChatGPT builds **one editable 3D model from your photo**. Check it against the original, then move the camera in your browser. If the client wants a wider shelf, edit it once and render every saved view again.

## One kitchen, two views

ChatGPT built this model from [one photo](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg). The second view shows the depth of the shelf beside the oven.

| Original camera angle | From the left |
| --- | --- |
| [![Clay view with the refrigerator partly out of frame](docs/clay-reference.png)](docs/clay-reference.png) | [![The same kitchen from the left, showing the full refrigerator and cabinet depth](docs/clay-left.png)](docs/clay-left.png) |

The fridge is partly out of frame. Its width is an estimate. Verify measurements on site.

## Try it with your photo

Give ChatGPT this repository, the [required tools](geometry/README.md#run-the-kitchen-demo) and a room photo.

> Read AGENTS.md and the modeling guide. Rebuild this room in 3D with Bob. Use Embree for clay previews. Check the camera angle against the photo and flag estimated dimensions. Return the GLB, .pipe file, project.json, photo overlay and four-view board.

The script checks that each solid is closed and has positive volume. Compare the matte *clay* preview with the photo using the 50% overlay.

## Generate a new image

Open the GLB in [Scout](scout/README.md#public-viewer). Frame your shot (9:16 for portrait) and save a clay render. Send it to ChatGPT with the original photo.

> Make a realistic image of this kitchen. Match the clay view’s layout and camera angle. Use the photo’s materials and lighting. Keep every door and drawer in place. Change only the upper cabinets to light oak.

ChatGPT may still change details. For exact geometry, [render the model directly in V2](geometry/README.md#render-with-v2).

[Technical guide](docs/guide.md) · [Check the reconstruction](docs/guide.md#check-the-reconstruction) · [Lighting and quality](geometry/README.md#lighting-and-quality)
