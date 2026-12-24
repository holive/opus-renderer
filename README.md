# Change the camera angle without changing the room

## Why use a 3D model?

Imagine moving the camera from the doorway to the far side of a kitchen island. Which cabinets should the island hide? How much of the space between the island and the stove should you see? An image generator can make a convincing picture and still get both wrong.

**You can check and fix the layout before generating the final image.** If the island is too deep, adjust it once in the 3D model. Every new angle then uses that same correction, leaving less for the image generator to guess.

## A simple example

Here’s the same kitchen viewed from the left. The original photo guides the colors, materials and lighting. The gray 3D view guides the camera angle and layout.

| 1. Original photo | 2. New angle in 3D | 3. ChatGPT result |
| --- | --- | --- |
| [![Kitchen seen straight on, with the fridge partly cropped](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg)](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg) | [![Gray model seen from the left, with the full fridge visible](docs/clay-left.png)](docs/clay-left.png) | [![AI-generated view from the left with stainless steel appliances and the basket beside the oven](docs/kitchen-left.png)](docs/kitchen-left.png) |

## 1. Start with your photo

Choose a photo that shows as much of the room as possible. Keep it for the last step. Give ChatGPT the photo and access to this repository in a workspace with the [required tools](geometry/README.md#install-bob). Ask it to build the model.

> Read AGENTS.md and the modeling guide. Rebuild this room in 3D with Bob. Match the camera to the photo and return only scene.glb.

## 2. Pick your angle

Open `scene.glb`, your 3D model, in [Scout](scout/README.md#public-viewer). Compare the [starting view](docs/clay-reference.png) with your photo. If something is missing, ask ChatGPT to fix the model first.

Move the camera until you like the shot. Save the gray preview, called a **clay render**. For another angle, move the camera again in the same model.

## 3. Give ChatGPT both images

Attach **your original photo first** and **the clay render second**. Here’s the prompt used for the kitchen above. Replace the fridge and basket with details you want to keep in your room.

> Create a realistic photo of this kitchen from the angle in image 2. Use image 1 for the colors, materials, lighting and objects. Follow image 2 exactly for the framing, perspective and position of every cabinet, drawer and appliance. Keep the full fridge on the left and the basket on the open shelf beside the oven. Keep the same design. Return one landscape image, 4:3.

Check the result against both images. ChatGPT can shift the framing or change small details. Anything hidden in the photo, like the full width of this fridge, is an estimate. Verify measurements on site.

[Technical guide](docs/guide.md) · [Check the reconstruction](docs/guide.md#check-the-reconstruction) · [Render the model directly in V2](geometry/README.md#render-with-v2) · [Lighting and quality](geometry/README.md#lighting-and-quality)
