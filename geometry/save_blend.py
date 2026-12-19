"""Optional static copy for Blender artists. Run only inside a fresh Blender process."""
import json
from pathlib import Path
import sys

import bpy

job = json.loads(Path(sys.argv[-1]).read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path('ambiente.glb').resolve()), merge_vertices=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.resolution_percentage = 100
scene.render.engine = 'BLENDER_WORKBENCH'
for obj in scene.objects:
    if obj.type != 'CAMERA':
        continue
    spec = job['cameras'][obj.name]
    cam = obj.data
    cam.sensor_fit = 'HORIZONTAL'
    cam.sensor_width = 36
    cam.shift_x, cam.shift_y = spec.get('shift', [0, 0])
    cam.clip_start = spec.get('near', .01)
    cam.clip_end = 500
    if 'ortho' in spec:
        cam.ortho_scale = spec['ortho']
    else:
        cam.lens = spec['lens']
primary = job['views'][0] if job['views'] else dict(camera='CAM_FRENTE', width=2004, height=1002)
scene.camera = scene.objects[primary['camera']]
scene.render.resolution_x = primary['width']
scene.render.resolution_y = primary['height']
glass = bpy.data.materials.new('Vidro Scout')
for name in job['glass_materials']:
    mesh = scene.objects[name].data
    mesh.materials.clear()
    mesh.materials.append(glass)
bpy.ops.wm.save_as_mainfile(filepath=str(Path('ambiente.blend').resolve()), compress=True)
