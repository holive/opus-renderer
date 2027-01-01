"""Export a 2:1 clay PNG with Blender 4.3+ (run in a fresh background process).

blender -b --factory-startup --python-exit-code 1 -P geometry/clay360.py -- scene.glb room.png --camera CAM_REF_01
blender -b Kitchen.blend --python-exit-code 1 -P geometry/clay360.py -- - kitchen.png --frame 192 --position 0 -3.6 1.55

Use '-' for the loaded blend. Coordinates are Blender world XYZ (Z up).
Defaults to the active or first imported perspective camera. Keeps heading,
levels the horizon, and ignores lens and roll. No changes are saved to source.
"""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source")
parser.add_argument("output", type=Path)
parser.add_argument("--camera")
parser.add_argument("--position", type=float, nargs=3)
parser.add_argument("--frame", type=int)
parser.add_argument("--width", type=int, default=2048)
parser.add_argument("--samples", type=int, default=16)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
if args.width < 64 or args.width % 2 or args.samples < 1:
    raise ValueError("Use an even width >= 64 and positive samples")
if args.output.suffix.lower() != ".png" or args.output.exists():
    raise ValueError("Choose a new .png output path")

if args.source != "-":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(Path(args.source).resolve()))
scene = bpy.context.scene
if args.frame is not None:
    scene.frame_set(args.frame)
bpy.context.view_layer.update()
cameras = [o for o in scene.objects if o.type == "CAMERA"]
if args.camera:
    ref = next((o for o in cameras if o.name == args.camera), None)
    if ref is None:
        raise ValueError(f"Unknown camera. Options: {[o.name for o in cameras]}")
else:
    ref = scene.camera or next((o for o in cameras if o.data.type == "PERSP"), None)
if not ref and not args.position:
    raise ValueError("Specify --position X Y Z or select a camera")

data = bpy.data.cameras.new("Panorama")
data.type = "PANO"
data.panorama_type = "EQUIRECTANGULAR"
data.clip_start = 0.01
cam = bpy.data.objects.new("Panorama", data)
scene.collection.objects.link(cam)
cam.location = args.position or ref.matrix_world.translation
forward = Vector((0, 1, 0))
if ref:
    direction = ref.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    direction.z = 0
    if direction.length > 0.0001:
        forward = direction
cam.rotation_euler = forward.to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

# Ambient occlusion provides contact shadows even in fully enclosed rooms.
clay = bpy.data.materials.new("Clay")
clay.use_nodes = True
tree = clay.node_tree
tree.nodes.clear()
ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
ao.inputs["Distance"].default_value = 1.2
ao.samples = 4
emit = tree.nodes.new("ShaderNodeEmission")
out = tree.nodes.new("ShaderNodeOutputMaterial")
# A soft directional gradient separates adjacent faces without scene lights.
geo = tree.nodes.new("ShaderNodeNewGeometry")
dot = tree.nodes.new("ShaderNodeVectorMath")
dot.operation = "DOT_PRODUCT"
dot.inputs[1].default_value = (-0.28, -0.18, 0.45)
bias = tree.nodes.new("ShaderNodeMath")
bias.operation = "ADD"
bias.inputs[1].default_value = 0.7
tree.links.new(geo.outputs["Normal"], dot.inputs[0])
tree.links.new(dot.outputs["Value"], bias.inputs[0])
tree.links.new(bias.outputs[0], emit.inputs["Strength"])
tree.links.new(ao.outputs["Color"], emit.inputs["Color"])
tree.links.new(emit.outputs[0], out.inputs["Surface"])
for obj in scene.objects:
    if obj.type == "MESH" and not obj.material_slots:
        obj.data.materials.append(clay)
bpy.context.view_layer.material_override = clay
scene.world = bpy.data.worlds.new("Clay background")
scene.world.color = (0.35,) * 3
render = scene.render
render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = False
render.use_border = render.use_compositing = render.use_sequencer = False
render.resolution_x = args.width
render.resolution_y = args.width // 2
render.resolution_percentage = 100
render.pixel_aspect_x = render.pixel_aspect_y = 1
render.image_settings.file_format = "PNG"
render.image_settings.color_mode = "RGB"
render.filepath = str(args.output.resolve())
bpy.ops.render.render(write_still=True)
