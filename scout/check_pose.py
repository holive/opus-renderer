import bpy
import sys
import json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from pathlib import Path

tests = json.loads(Path(sys.argv[-1]).read_text())
errors = []
for test in tests:
    scene = next(s for s in bpy.data.scenes if s.name.startswith("Scout %02d " % test['i']))
    for xyz, u, v in test['samples']:
        pt = Vector(xyz) / scene.unit_settings.scale_length
        a, b, z = world_to_camera_view(scene, scene.camera, pt)
        assert z > 0
        errors.append(max(abs(u-a)*scene.render.resolution_x, abs(v-b)*scene.render.resolution_y))
print('Views', len(tests), 'points', len(errors), 'max pixel delta', max(errors))
assert max(errors) < .05
